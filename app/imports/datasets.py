"""Private, reversible dataset ingestion and local lexical retrieval.

This is an indexing workflow, not model-weight training. Source text never
leaves the app: only text-like files are read, and uploaded archives are not
retained. Dataset chunks stay in the dedicated memory database.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import logging
import re
import stat
import uuid
import zipfile
from pathlib import PurePosixPath
from typing import Any

from app.core.db import execute, execute_script, fetch_all, fetch_one, get_memory_conn, q
from app.memory.secrets import secret_label

log = logging.getLogger("jarvis")

MAX_ARCHIVE_FILES = 1_000
MAX_EXPANDED_BYTES = 250 * 1024 * 1024
MAX_MEMBER_BYTES = 32 * 1024 * 1024
MAX_TEXT_BYTES = 24 * 1024 * 1024
MAX_UPLOAD_BYTES = 64 * 1024 * 1024
MAX_DOCUMENT_CHARS = 2_000_000
CHUNK_CHARS = 1_200
CHUNK_OVERLAP = 150
ALLOWED_SUFFIXES = {".txt", ".md", ".markdown", ".json", ".jsonl", ".csv", ".html", ".htm"}
SENSITIVE_NAMES = {"light_metadata", "user_metadata", "account", "profile", "login"}


class DatasetError(ValueError):
    """A dataset cannot safely be parsed or changed."""


DatasetIssue = tuple[str, str] | tuple[str, str, str]


def init_db() -> None:
    with get_memory_conn() as conn:
        execute_script(conn, """
        CREATE TABLE IF NOT EXISTS dataset_batches (
            batch_id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            status TEXT NOT NULL,
            files_total INTEGER NOT NULL,
            files_processed INTEGER NOT NULL DEFAULT 0,
            records_total INTEGER NOT NULL DEFAULT 0,
            chunks_total INTEGER NOT NULL DEFAULT 0,
            skipped_count INTEGER NOT NULL DEFAULT 0,
            quarantined_count INTEGER NOT NULL DEFAULT 0,
            bytes_total INTEGER NOT NULL DEFAULT 0,
            error TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP NOT NULL DEFAULT {now},
            updated_at TIMESTAMP NOT NULL DEFAULT {now}
        );
        CREATE TABLE IF NOT EXISTS dataset_chunks (
            chunk_id TEXT PRIMARY KEY,
            batch_id TEXT NOT NULL,
            file_name TEXT NOT NULL,
            ordinal INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP NOT NULL DEFAULT {now}
        );
        CREATE TABLE IF NOT EXISTS dataset_issues (
            issue_id TEXT PRIMARY KEY,
            batch_id TEXT NOT NULL,
            source_path TEXT NOT NULL,
            reason TEXT NOT NULL,
            preview TEXT NOT NULL DEFAULT '',
            occurrences INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL DEFAULT {now}
        );
        CREATE INDEX IF NOT EXISTS idx_dataset_chunks_batch
            ON dataset_chunks(batch_id);
        CREATE INDEX IF NOT EXISTS idx_dataset_issues_batch
            ON dataset_issues(batch_id);
        CREATE INDEX IF NOT EXISTS idx_dataset_batches_created
            ON dataset_batches(created_at);
        """.format(now="NOW()" if _postgres() else "CURRENT_TIMESTAMP"))
        if _postgres():
            execute(conn, "ALTER TABLE dataset_issues ADD COLUMN IF NOT EXISTS preview TEXT NOT NULL DEFAULT ''")
        else:
            columns = fetch_all(conn, "PRAGMA table_info(dataset_issues)")
            if not any(column["name"] == "preview" for column in columns):
                execute(conn, "ALTER TABLE dataset_issues ADD COLUMN preview TEXT NOT NULL DEFAULT ''")
        execute(conn, """UPDATE dataset_batches SET status='failed',
            error='Processing was interrupted by an application restart. You can undo this batch.',
            updated_at=CURRENT_TIMESTAMP WHERE status IN ('queued','processing')""")


def create_batch(label: str, files_total: int, bytes_total: int) -> str:
    batch_id = f"ds_{uuid.uuid4().hex[:16]}"
    with get_memory_conn() as conn:
        execute(conn, """INSERT INTO dataset_batches
            (batch_id,label,status,files_total,bytes_total)
            VALUES (?,?, 'queued', ?, ?)""", (batch_id, _clean_name(label), files_total, bytes_total))
    return batch_id


def process_batch(batch_id: str, files: list[tuple[str, bytes]]) -> None:
    """Parse source files and persist progress as each file completes."""
    _update(batch_id, status="processing", error="")
    records = chunks = skipped = quarantined = processed = 0
    seen_hashes: set[str] = set()
    try:
        for file_name, payload in files:
            safe_name = _clean_name(file_name)
            try:
                documents, parsed_issues = _read_upload(safe_name, payload)
                file_issues: list[DatasetIssue] = list(parsed_issues)
                skipped += len(file_issues)
                pending_chunks: list[tuple[str, str, str, int, str]] = []
                for source_name, text in documents:
                    normalized = _normalize(text)
                    if not normalized:
                        skipped += 1
                        file_issues.append((source_name, "empty_text"))
                        continue
                    credential_kind = secret_label("note", normalized)
                    if credential_kind:
                        quarantined += 1
                        file_issues.append((
                            source_name, f"credential_pattern_{credential_kind}",
                            _credential_preview(normalized, credential_kind),
                        ))
                        continue
                    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
                    if digest in seen_hashes:
                        skipped += 1
                        file_issues.append((source_name, "duplicate_content"))
                        continue
                    seen_hashes.add(digest)
                    if len(normalized) > MAX_DOCUMENT_CHARS:
                        normalized = normalized[:MAX_DOCUMENT_CHARS]
                        skipped += 1
                        file_issues.append((source_name, "document_truncated"))
                    records += 1
                    pieces = _chunks(normalized)
                    for piece in pieces:
                        pending_chunks.append((
                            f"{batch_id}_{uuid.uuid4().hex[:16]}", batch_id,
                            _clean_name(source_name), len(pending_chunks), piece,
                        ))
                _save_chunks(pending_chunks)
                chunks += len(pending_chunks)
            except (DatasetError, UnicodeError, json.JSONDecodeError, csv.Error, zipfile.BadZipFile) as exc:
                skipped += 1
                file_issues = [(safe_name, "archive_or_file_rejected")]
                log.info("dataset member skipped (%s): %s", type(exc).__name__, safe_name)
            _save_issues(batch_id, file_issues)
            processed += 1
            _update(batch_id, status="processing", files_processed=processed,
                    records_total=records, chunks_total=chunks, skipped_count=skipped,
                    quarantined_count=quarantined)
        _update(batch_id, status="ready", files_processed=processed,
                records_total=records, chunks_total=chunks, skipped_count=skipped,
                quarantined_count=quarantined)
    except Exception as exc:
        log.exception("dataset batch processing failed")
        _update(batch_id, status="failed", files_processed=processed,
                records_total=records, chunks_total=chunks, skipped_count=skipped,
                quarantined_count=quarantined,
                error=f"Processing stopped ({type(exc).__name__}). You can undo this batch.")


def list_batches() -> list[dict[str, Any]]:
    with get_memory_conn() as conn:
        return fetch_all(conn, """SELECT batch_id,label,status,files_total,files_processed,
            records_total,chunks_total,skipped_count,quarantined_count,bytes_total,error,
            created_at,updated_at FROM dataset_batches ORDER BY created_at DESC LIMIT 100""")


def get_batch(batch_id: str) -> dict[str, Any] | None:
    with get_memory_conn() as conn:
        return fetch_one(conn, """SELECT batch_id,label,status,files_total,files_processed,
            records_total,chunks_total,skipped_count,quarantined_count,bytes_total,error,
            created_at,updated_at FROM dataset_batches WHERE batch_id=?""", (batch_id,))


def delete_batch(batch_id: str) -> bool:
    with get_memory_conn() as conn:
        cursor = conn.execute(q("""UPDATE dataset_batches SET status='deleting'
            WHERE batch_id=? AND status IN ('ready','failed')"""), (batch_id,))
        if cursor.rowcount == 0:
            row = fetch_one(conn, "SELECT status FROM dataset_batches WHERE batch_id=?", (batch_id,))
            if not row:
                return False
            raise DatasetError("Wait for indexing to finish before removing this dataset.")
        execute(conn, "DELETE FROM dataset_chunks WHERE batch_id=?", (batch_id,))
        execute(conn, "DELETE FROM dataset_issues WHERE batch_id=?", (batch_id,))
        execute(conn, "DELETE FROM dataset_batches WHERE batch_id=?", (batch_id,))
    return True


def list_issues(batch_id: str) -> list[dict[str, Any]]:
    with get_memory_conn() as conn:
        return fetch_all(conn, """SELECT source_path,reason,preview,occurrences
            FROM dataset_issues WHERE batch_id=?
            ORDER BY reason,source_path LIMIT 500""", (batch_id,))


def search(query: str, limit: int = 10) -> list[dict[str, Any]]:
    terms = [term.lower() for term in re.findall(r"[\w'-]+", query) if len(term) > 1]
    if not terms:
        return []
    with get_memory_conn() as conn:
        rows = fetch_all(conn, """SELECT c.batch_id,c.file_name,c.content,b.label
            FROM dataset_chunks c JOIN dataset_batches b ON b.batch_id=c.batch_id
            WHERE b.status='ready' ORDER BY c.created_at DESC LIMIT 10000""")
    ranked = []
    for row in rows:
        text = row["content"]
        lowered = text.lower()
        score = sum(lowered.count(term) for term in terms)
        if score:
            ranked.append((score, row))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [{**row, "score": score} for score, row in ranked[:max(1, min(limit, 25))]]


def _read_upload(name: str, payload: bytes) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    suffix = PurePosixPath(name).suffix.lower()
    if PurePosixPath(name).stem.lower() in SENSITIVE_NAMES:
        return [], [(name, "sensitive_metadata")]
    if suffix == ".zip":
        try:
            docs, issues = _read_zip(payload)
        except (DatasetError, zipfile.BadZipFile):
            return [], [(name, "archive_rejected")]
        return (
            [(f"{name}!/{member}", text) for member, text in docs],
            [(f"{name}!/{source}", reason) for source, reason in issues],
        )
    if suffix not in ALLOWED_SUFFIXES:
        return [], [(name, "unsupported_format")]
    try:
        return [(name, text) for text in _parse_member(name, payload)], []
    except (UnicodeError, json.JSONDecodeError, csv.Error, DatasetError):
        return [], [(name, "invalid_text_or_json")]


def _read_zip(payload: bytes) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except zipfile.BadZipFile as exc:
        raise DatasetError("invalid ZIP") from exc
    members = archive.infolist()
    if len(members) > MAX_ARCHIVE_FILES:
        raise DatasetError("too many archive members")
    expanded = sum(member.file_size for member in members)
    if expanded > MAX_EXPANDED_BYTES:
        raise DatasetError("archive expansion limit exceeded")
    docs: list[tuple[str, str]] = []
    issues: list[tuple[str, str]] = []
    with archive:
        for member in members:
            path = PurePosixPath(member.filename)
            if member.is_dir():
                continue
            mode = member.external_attr >> 16
            if path.is_absolute() or ".." in path.parts or stat.S_ISLNK(mode):
                issues.append((member.filename, "unsafe_archive_path"))
                continue
            if member.file_size > MAX_MEMBER_BYTES or member.file_size < 0:
                issues.append((member.filename, "member_size_limit"))
                continue
            if any(part.lower().split(".")[0] in SENSITIVE_NAMES for part in path.parts):
                issues.append((member.filename, "sensitive_metadata"))
                continue
            if path.suffix.lower() not in ALLOWED_SUFFIXES:
                issues.append((member.filename, "unsupported_format"))
                continue
            raw = archive.read(member)
            if len(raw) > MAX_TEXT_BYTES:
                issues.append((member.filename, "text_size_limit"))
                continue
            try:
                docs.extend((member.filename, text) for text in _parse_member(member.filename, raw))
            except DatasetError:
                issues.append((member.filename, "text_size_limit"))
            except (UnicodeError, json.JSONDecodeError, csv.Error):
                issues.append((member.filename, "invalid_text_or_json"))
    return docs, issues


def _parse_member(name: str, raw: bytes) -> list[str]:
    if len(raw) > MAX_TEXT_BYTES:
        raise DatasetError("text file is too large")
    suffix = PurePosixPath(name).suffix.lower()
    text = raw.decode("utf-8-sig")
    if suffix == ".jsonl":
        docs = []
        for line in text.splitlines():
            if line.strip():
                docs.extend(_extract_json(json.loads(line)))
        return docs
    if suffix == ".json":
        return _extract_json(json.loads(text))
    if suffix == ".csv":
        return [" | ".join(row) for row in csv.reader(io.StringIO(text)) if any(cell.strip() for cell in row)]
    if suffix in {".html", ".htm"}:
        text = re.sub(r"(?is)<(script|style|head)\b[^>]*>.*?</\1>", " ", text)
        text = re.sub(r"(?s)<[^>]+>", " ", text)
        text = html.unescape(text)
    return [text]


def _extract_json(value: Any, role: str = "") -> list[str]:
    """Extract text records without treating metadata as training content."""
    results: list[str] = []
    if isinstance(value, dict):
        claude_messages = value.get("chat_messages")
        if isinstance(claude_messages, list):
            for message in claude_messages:
                if not isinstance(message, dict):
                    continue
                sender = str(message.get("sender") or "").lower()
                if sender not in {"human", "user", "assistant"}:
                    continue
                message_text = message.get("text")
                if isinstance(message_text, str) and message_text.strip():
                    results.append(message_text)
                else:
                    results.extend(_extract_json(message.get("content"), sender))
            return results

        mapping = value.get("mapping")
        if isinstance(mapping, dict):
            for node in mapping.values():
                message = node.get("message") if isinstance(node, dict) else None
                if not isinstance(message, dict):
                    continue
                author = message.get("author")
                author_role = author.get("role") if isinstance(author, dict) else ""
                if author_role not in {"user", "assistant"}:
                    continue
                results.extend(_extract_json(message.get("content"), str(author_role)))
            return results

        # An individual chat message: extract its text once and do not recurse
        # into duplicate renderings, annotations, or hidden metadata.
        author = value.get("author")
        role_value = value.get("role") or value.get("sender")
        if not role_value and isinstance(author, dict):
            role_value = author.get("role")
        next_role = str(role_value or role).lower()
        if next_role in {"user", "human", "assistant"}:
            if isinstance(value.get("text"), str):
                return [value["text"]]
            content = value.get("content")
            if isinstance(content, str):
                return [content]
            if isinstance(content, dict):
                parts = content.get("parts")
                if isinstance(parts, list):
                    return [part for part in parts if isinstance(part, str)]
                if isinstance(content.get("text"), str):
                    return [content["text"]]

        role_value = value.get("role") or value.get("sender") or value.get("author")
        if isinstance(role_value, dict):
            role_value = role_value.get("role")
        next_role = str(role_value).lower() if role_value is not None else role
        for key, item in value.items():
            lowered = str(key).lower()
            if lowered in {"role", "sender"} or (lowered == "author" and not isinstance(item, dict)):
                continue
            if lowered in {"email", "phone", "password", "token", "ip_address", "user_id"}:
                continue
            if isinstance(item, str) and lowered in {"text", "content", "message", "prompt", "response"}:
                if next_role in {"system", "developer", "tool"}:
                    continue
                results.append(item)
            else:
                results.extend(_extract_json(item, next_role))
    elif isinstance(value, list):
        for item in value:
            results.extend(_extract_json(item, role))
    elif isinstance(value, str) and role in {"user", "human", "assistant"}:
        results.append(value)
    return results


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _chunks(text: str) -> list[str]:
    result = []
    start = 0
    while start < len(text):
        end = min(len(text), start + CHUNK_CHARS)
        if end < len(text):
            boundary = text.rfind(" ", start + CHUNK_CHARS // 2, end)
            if boundary > start:
                end = boundary
        result.append(text[start:end].strip())
        if end == len(text):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return [chunk for chunk in result if chunk]


def _save_chunks(rows: list[tuple[str, str, str, int, str]]) -> None:
    if not rows:
        return
    with get_memory_conn() as conn:
        cursor = conn.cursor()
        try:
            cursor.executemany(q("""INSERT INTO dataset_chunks
                (chunk_id,batch_id,file_name,ordinal,content) VALUES (?,?,?,?,?)"""), rows)
        finally:
            cursor.close()


def _save_issues(batch_id: str, issues: list[DatasetIssue]) -> None:
    if not issues:
        return
    counts: dict[tuple[str, str, str], int] = {}
    for issue in issues:
        source, reason = issue[:2]
        preview = issue[2] if len(issue) > 2 else ""
        key = (_clean_name(source), reason, preview)
        counts[key] = counts.get(key, 0) + 1
    rows = [
        (f"{batch_id}_{uuid.uuid4().hex[:16]}", batch_id, source, reason, preview, count)
        for (source, reason, preview), count in counts.items()
    ]
    with get_memory_conn() as conn:
        cursor = conn.cursor()
        try:
            cursor.executemany(q("""INSERT INTO dataset_issues
                (issue_id,batch_id,source_path,reason,preview,occurrences) VALUES (?,?,?,?,?,?)"""), rows)
        finally:
            cursor.close()


def _credential_preview(text: str, kind: str) -> str:
    """Return a short owner-visible excerpt that includes the matched value."""
    patterns = {
        "authorization": re.compile(
            r"(?i)\bBearer\s+[^\s\"',}]+|authorization\s*[:=]\s*[^\s\"',}]+"
        ),
        "password": re.compile(
            r"(?i)password\s*[:=]\s*[^\s\"',}]+|passwd\s*[:=]\s*[^\s\"',}]+|pwd\s*[:=]\s*[^\s\"',}]+"
        ),
        "secret": re.compile(
            r"(?i)(?:secret|token|api[_-]?key|access[_-]?key|private[_-]?key)\s*[:=]\s*[^\s\"',}]+"
        ),
    }
    match = patterns.get(kind, re.compile(re.escape(kind))).search(text)
    if not match:
        return text[:320]
    start = max(0, match.start() - 100)
    end = min(len(text), match.end() + 100)
    excerpt = text[start:end]
    return ("…" if start else "") + excerpt + ("…" if end < len(text) else "")


def _update(batch_id: str, **fields: Any) -> None:
    allowed = {
        "status", "files_processed", "records_total", "chunks_total",
        "skipped_count", "quarantined_count", "error",
    }
    if not any(key in allowed for key in fields):
        return
    with get_memory_conn() as conn:
        execute(conn, """UPDATE dataset_batches SET
            status=COALESCE(?,status), files_processed=COALESCE(?,files_processed),
            records_total=COALESCE(?,records_total), chunks_total=COALESCE(?,chunks_total),
            skipped_count=COALESCE(?,skipped_count), quarantined_count=COALESCE(?,quarantined_count),
            error=COALESCE(?,error), updated_at=CURRENT_TIMESTAMP WHERE batch_id=?""",
            (fields.get("status"), fields.get("files_processed"), fields.get("records_total"),
             fields.get("chunks_total"), fields.get("skipped_count"), fields.get("quarantined_count"),
             fields.get("error"), batch_id))


def _clean_name(name: str) -> str:
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        return "uploaded-file"
    clean = [re.sub(r"[^\w .()_-]", "_", part)[:100] for part in path.parts if part not in {"", "."}]
    return "/".join(clean)[:240] or "uploaded-file"


def _postgres() -> bool:
    from app.core.db import is_postgres

    return is_postgres()
