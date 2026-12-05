"""Facts proposed from chat. Sensitive categories are dropped and nothing is accepted alone.

Table: `continuity_memory_candidates` (never `memory_candidates` — that name
belongs to `app/brain/candidates.py`). See D-058.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.db import execute, fetch_all, fetch_one, get_conn, is_postgres

_TABLE = "continuity_memory_candidates"

_CATEGORIES: dict[str, tuple[str, ...]] = {
    "emotion": ("i feel", "i'm sad", "i am sad", "depressed", "anxious", "feel low"),
    "health": ("blood pressure", "diagnosis", "symptom", "medication", "heart rate"),
    "finance": ("salary", "account number", "bank balance", "pan card"),
    "identity": ("passport", "aadhaar", "aadhar"),
    "relationship": ("my wife", "my husband", "my girlfriend", "my boyfriend", "broke up"),
}


class CandidateError(ValueError):
    """The candidate cannot be stored."""


def category(text: str) -> str | None:
    """The first sensitive category in the text, if any."""
    lowered = text.lower()
    for name, phrases in _CATEGORIES.items():
        if any(phrase in lowered for phrase in phrases):
            return name
    return None


def _table_exists(conn: Any, name: str) -> bool:
    if is_postgres():
        row = fetch_one(
            conn,
            "SELECT 1 AS ok FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = ?",
            (name,),
        )
        return row is not None
    row = fetch_one(
        conn,
        "SELECT 1 AS ok FROM sqlite_master WHERE type = 'table' AND name = ?",
        (name,),
    )
    return row is not None


def _has_column(conn: Any, table: str, column: str) -> bool:
    if is_postgres():
        row = fetch_one(
            conn,
            "SELECT 1 AS ok FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = ? AND column_name = ?",
            (table, column),
        )
        return row is not None
    rows = fetch_all(conn, f"PRAGMA table_info({table})")
    return any(str(row["name"]) == column for row in rows)


def init_db() -> None:
    with get_conn() as conn:
        # Continuity candidates used a `body` column; brain uses `value`.
        # Rename only a continuity-shaped legacy table so brain data stays put.
        if (
            not _table_exists(conn, _TABLE)
            and _table_exists(conn, "memory_candidates")
            and _has_column(conn, "memory_candidates", "body")
            and not _has_column(conn, "memory_candidates", "value")
        ):
            conn.execute("ALTER TABLE memory_candidates RENAME TO continuity_memory_candidates")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS continuity_memory_candidates (
                candidate_id TEXT PRIMARY KEY,
                body TEXT NOT NULL,
                status TEXT NOT NULL,
                source_turn_id TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def consider(text: str, *, source_turn_id: str) -> dict[str, str] | None:
    """Store an explicit location fact as pending. Sensitive text is not stored."""
    if category(text):
        return None
    lowered = text.lower()
    if "i moved to" not in lowered and "i live in" not in lowered:
        return None
    init_db()
    candidate_id = f"cand_{uuid.uuid4().hex[:16]}"
    with get_conn() as conn:
        execute(
            conn,
            """INSERT INTO continuity_memory_candidates (candidate_id, body, status, source_turn_id, created_at)
               VALUES (?, ?, 'pending', ?, CURRENT_TIMESTAMP)""",
            (candidate_id, text.strip(), source_turn_id),
        )
        row = fetch_one(
            conn, "SELECT status FROM continuity_memory_candidates WHERE candidate_id = ?", (candidate_id,)
        )
    if row is None:
        raise CandidateError("the candidate was not stored")
    return {"candidate_id": candidate_id, "status": str(row["status"]), "body": text.strip()}


def accept(candidate_id: str) -> dict[str, Any]:
    """The owner accepts a pending candidate. consider() never calls this."""
    init_db()
    with get_conn() as conn:
        execute(
            conn,
            "UPDATE continuity_memory_candidates SET status = 'accepted' WHERE candidate_id = ? AND status = 'pending'",
            (candidate_id,),
        )
        row = fetch_one(
            conn, "SELECT status FROM continuity_memory_candidates WHERE candidate_id = ?", (candidate_id,)
        )
    if row is None or row["status"] != "accepted":
        raise CandidateError("only a pending candidate can be accepted")
    return {"candidate_id": candidate_id, "status": "accepted"}
