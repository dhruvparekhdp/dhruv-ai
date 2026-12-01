"""Pack chunks. The same hash is stored once. Search is a term match over stored text."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from app.core.db import execute, fetch_all, fetch_one, get_conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS knowledge_chunks (
                chunk_id TEXT PRIMARY KEY,
                pack TEXT NOT NULL,
                source_uri TEXT NOT NULL,
                source_title TEXT NOT NULL,
                text TEXT NOT NULL,
                sha256 TEXT NOT NULL UNIQUE,
                sensitivity TEXT NOT NULL
            )"""
        )


def add_chunk(*, pack: str, source_uri: str, source_title: str, text: str, sensitivity: str = "normal") -> str:
    """Insert a chunk. A repeated hash returns the existing id."""
    init_db()
    digest = hashlib.sha256(text.encode()).hexdigest()
    with get_conn() as conn:
        existing = fetch_one(conn, "SELECT chunk_id FROM knowledge_chunks WHERE sha256 = ?", (digest,))
        if existing is not None:
            return str(existing["chunk_id"])
        chunk_id = f"chunk_{uuid.uuid4().hex[:16]}"
        execute(
            conn,
            """INSERT INTO knowledge_chunks
               (chunk_id, pack, source_uri, source_title, text, sha256, sensitivity)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (chunk_id, pack, source_uri, source_title, text, digest, sensitivity),
        )
    return chunk_id


def search(query: str, *, packs: list[str] | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Term match. An empty pack list searches every stored pack."""
    init_db()
    needle = query.strip().lower()
    if not needle:
        return []
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            "SELECT chunk_id, pack, source_uri, source_title, text, sensitivity FROM knowledge_chunks",
        )
    found: list[dict[str, Any]] = []
    allowed = set(packs or [])
    for row in rows:
        if allowed and row["pack"] not in allowed:
            continue
        if needle in str(row["text"]).lower():
            found.append(
                {
                    "chunk_id": row["chunk_id"],
                    "pack": row["pack"],
                    "source_uri": row["source_uri"],
                    "source_title": row["source_title"],
                    "sensitivity": row["sensitivity"],
                }
            )
        if len(found) >= limit:
            break
    return found
