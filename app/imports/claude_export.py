"""Read a Claude export without treating it as truth.

The archive stays in the caller's private storage. This module checks the zip
before reading it, turns supported conversations into a preview, and writes a
memory candidate only for an explicit user statement. Assistant text stays a
hypothesis and is not stored as a fact.
"""

from __future__ import annotations

import json
import re
import uuid
import zipfile
from io import BytesIO
from pathlib import PurePosixPath
from typing import Any

from app.brain import candidates
from app.memory.secrets import secret_label

_PRIVATE = re.compile(
    r"(?i)\b(diagnos\w*|medication|therapy|depressed|suicidal|salary|bank account|"
    r"my partner|dating)\b"
)

MAX_FILES = 50
MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_UNCOMPRESSED = 8 * 1024 * 1024
MAX_MEMBER = 2 * 1024 * 1024


class ArchiveError(ValueError):
    """The archive or a review action was refused."""


def inspect_archive(payload: bytes) -> dict[str, Any]:
    """Reject traversal, absolute paths, and oversized archives before parsing."""
    if len(payload) > MAX_ARCHIVE_BYTES:
        raise ArchiveError("compressed archive is too large")
    try:
        archive = zipfile.ZipFile(BytesIO(payload))
    except zipfile.BadZipFile as exc:
        raise ArchiveError("not a zip archive") from exc
    names = archive.namelist()
    if len(names) > MAX_FILES:
        raise ArchiveError("too many files")
    total = 0
    for info in archive.infolist():
        _refuse_path(info.filename)
        if info.file_size > MAX_MEMBER:
            raise ArchiveError("a file is too large")
        total += info.file_size
        if total > MAX_UNCOMPRESSED:
            raise ArchiveError("uncompressed archive is too large")
    return {"files": len(names), "uncompressed_bytes": total, "names": names}


def load_preview(payload: bytes) -> dict[str, Any]:
    """Parse conversations.json into a review preview. Does not write memory."""
    info = inspect_archive(payload)
    if "conversations.json" not in info["names"]:
        raise ArchiveError("conversations.json is missing")
    with zipfile.ZipFile(BytesIO(payload)) as archive, archive.open("conversations.json") as conversation_file:
        raw = conversation_file.read(MAX_MEMBER + 1)
    if len(raw) > MAX_MEMBER:
        raise ArchiveError("conversations.json is too large")
    try:
        document = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ArchiveError("conversations.json is not valid JSON") from exc
    if not isinstance(document, list):
        raise ArchiveError("conversations.json must be a list")
    batch_id = f"imp_{uuid.uuid4().hex[:16]}"
    messages: list[dict[str, Any]] = []
    proposals: list[dict[str, Any]] = []
    for conversation in document:
        if not isinstance(conversation, dict):
            continue
        conversation_id = str(conversation.get("uuid") or "")
        rows = conversation.get("chat_messages")
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            message = _message(conversation_id, row)
            messages.append(message)
            proposal = _proposal(batch_id, message)
            if proposal is not None:
                proposals.append(proposal)
    return {"batch_id": batch_id, "messages": messages, "proposals": proposals}


def accept_proposal(candidate_id: str) -> dict[str, Any]:
    """Accept one reviewed user proposal. Assistant text cannot become a fact."""
    row = candidates.get(candidate_id)
    if row is None or not str(row.get("rationale") or "").startswith("claude-import:"):
        raise ArchiveError("not an import proposal")
    if row["candidate_type"] == "hypothesis" or row["sensitivity"] == "private":
        raise ArchiveError("this import text cannot become a fact")
    return candidates.accept(candidate_id)


def list_batch(batch_id: str) -> list[dict[str, Any]]:
    """Return reviewable candidates for one import batch, never raw assistant chat."""
    if not batch_id.startswith("imp_"):
        raise ArchiveError("unknown import batch")
    from app.core.db import fetch_all, get_conn

    prefix = f"claude-import:{batch_id}:"
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            """
            SELECT * FROM memory_candidates
            WHERE rationale LIKE ?
            ORDER BY created_at, candidate_id
            """,
            (prefix + "%",),
        )
    return [dict(row) for row in rows]


def delete_batch(batch_id: str) -> int:
    """Delete proposals from one import. Accepted facts are removed too.

    memory_store records the deletion. The candidate row is removed after that.
    """
    if not batch_id.startswith("imp_"):
        raise ArchiveError("unknown import batch")
    prefix = f"claude-import:{batch_id}:"
    from app.core.db import fetch_all, get_conn

    with get_conn() as conn:
        rows = fetch_all(
            conn,
            "SELECT candidate_id FROM memory_candidates WHERE rationale LIKE ?",
            (prefix + "%",),
        )
    removed = 0
    for row in rows:
        if candidates.delete(str(row["candidate_id"])):
            removed += 1
    return removed


def _refuse_path(name: str) -> None:
    if not name or name.startswith(("/", "\\")) or "\\" in name:
        raise ArchiveError("archive path is not allowed")
    parts = PurePosixPath(name).parts
    if ".." in parts or any(part.startswith("/") for part in parts):
        raise ArchiveError("archive path is not allowed")


def _message(conversation_id: str, row: dict[str, Any]) -> dict[str, Any]:
    sender = str(row.get("sender") or "").lower()
    role = "user" if sender in {"human", "user"} else "assistant"
    return {
        "conversation_id": conversation_id,
        "role": role,
        "text": str(row.get("text") or ""),
        "created_at": str(row.get("created_at") or ""),
    }


def _proposal(batch_id: str, message: dict[str, Any]) -> dict[str, Any] | None:
    text = str(message["text"]).strip()
    if not text:
        return None
    if message["role"] != "user":
        return {
            "role": "assistant",
            "status": "hypothesis",
            "candidate_id": "",
            "text": text[:240],
        }
    if secret_label("note", text) or _PRIVATE.search(text):
        return {"role": "user", "status": "quarantined", "candidate_id": "", "text": ""}
    if "remember that" not in text.lower() and "i prefer" not in text.lower() and "i like" not in text.lower():
        return None
    rationale = f"claude-import:{batch_id}:{uuid.uuid4().hex[:8]}"
    row = candidates.propose_from_user(text, message["conversation_id"])
    created: dict[str, Any] | None
    if not row:
        kind = "preference" if "prefer" in text.lower() or "i like" in text.lower() else "fact"
        created = candidates.create(
            value=text[:500],
            candidate_type=kind,
            rationale=rationale,
            source_trajectory_id=message["conversation_id"],
            dedupe_key=rationale,
            confidence=0.4,
        )
    else:
        created = candidates.get(row)
    if created is None:
        return None
    from app.core.db import execute, get_conn

    with get_conn() as conn:
        execute(
            conn,
            "UPDATE memory_candidates SET rationale = ? WHERE candidate_id = ?",
            (rationale, created["candidate_id"]),
        )
    return {
        "role": "user",
        "status": "proposed",
        "candidate_id": created["candidate_id"],
        "text": "",
    }
