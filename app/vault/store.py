"""Vault documents: indexed text derived from Markdown notes (scaffold)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.db import ddl_types, execute, execute_script, fetch_all, fetch_one, get_conn


class VaultError(ValueError):
    """Invalid vault operation."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def init_db() -> None:
    t = ddl_types()
    script = f"""
    CREATE TABLE IF NOT EXISTS vault_documents (
        doc_id      TEXT PRIMARY KEY,
        path        TEXT NOT NULL UNIQUE,
        title       TEXT NOT NULL DEFAULT '',
        body_text   TEXT NOT NULL DEFAULT '',
        sha256      TEXT NOT NULL DEFAULT '',
        status      TEXT NOT NULL DEFAULT 'active',
        created_at  {t["ts"]}
    );
    """
    with get_conn() as conn:
        execute_script(conn, script)


def upsert_document(
    path: str,
    *,
    title: str = "",
    body_text: str = "",
    status: str = "active",
) -> dict[str, Any]:
    """Insert or replace a document keyed by filesystem path."""
    path = (path or "").strip()
    if not path:
        raise VaultError("path is required")
    digest = hashlib.sha256(body_text.encode("utf-8")).hexdigest()
    stamp = _now()
    with get_conn() as conn:
        existing = fetch_one(conn, "SELECT doc_id FROM vault_documents WHERE path = ?", (path,))
        if existing:
            execute(
                conn,
                """
                UPDATE vault_documents
                SET title = ?, body_text = ?, sha256 = ?, status = ?
                WHERE path = ?
                """,
                (title, body_text, digest, status, path),
            )
            doc_id = existing["doc_id"]
        else:
            doc_id = f"vdoc_{uuid.uuid4().hex[:16]}"
            execute(
                conn,
                """
                INSERT INTO vault_documents (
                    doc_id, path, title, body_text, sha256, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (doc_id, path, title, body_text, digest, status, stamp),
            )
    row = get(doc_id)
    if row is None:
        raise VaultError("upsert failed")
    return row


def get(doc_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT * FROM vault_documents WHERE doc_id = ?", (doc_id,))
    return _clean(row) if row else None


def search(query: str, limit: int = 20) -> list[dict[str, Any]]:
    needle = (query or "").strip().lower()
    if not needle:
        return []
    with get_conn() as conn:
        if needle in {"*", "all"}:
            rows = fetch_all(
                conn,
                """
                SELECT * FROM vault_documents
                WHERE status = 'active'
                ORDER BY created_at DESC, doc_id DESC LIMIT ?
                """,
                (limit,),
            )
        else:
            pattern = f"%{needle}%"
            rows = fetch_all(
                conn,
                """
                SELECT * FROM vault_documents
                WHERE status = 'active'
                  AND (LOWER(title) LIKE ? OR LOWER(body_text) LIKE ? OR LOWER(path) LIKE ?)
                ORDER BY created_at DESC, doc_id DESC LIMIT ?
                """,
                (pattern, pattern, pattern, limit),
            )
    return [_clean(r) for r in rows]


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(row)
    if cleaned.get("created_at") is not None:
        cleaned["created_at"] = str(cleaned["created_at"])
    return cleaned