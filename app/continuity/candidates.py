"""Facts proposed from chat. Sensitive categories are dropped and nothing is accepted alone."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.db import execute, fetch_one, get_conn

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


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS memory_candidates (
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
            """INSERT INTO memory_candidates (candidate_id, body, status, source_turn_id, created_at)
               VALUES (?, ?, 'pending', ?, CURRENT_TIMESTAMP)""",
            (candidate_id, text.strip(), source_turn_id),
        )
        row = fetch_one(conn, "SELECT status FROM memory_candidates WHERE candidate_id = ?", (candidate_id,))
    if row is None:
        raise CandidateError("the candidate was not stored")
    return {"candidate_id": candidate_id, "status": str(row["status"]), "body": text.strip()}


def accept(candidate_id: str) -> dict[str, Any]:
    """The owner accepts a pending candidate. consider() never calls this."""
    init_db()
    with get_conn() as conn:
        execute(
            conn,
            "UPDATE memory_candidates SET status = 'accepted' WHERE candidate_id = ? AND status = 'pending'",
            (candidate_id,),
        )
        row = fetch_one(conn, "SELECT status FROM memory_candidates WHERE candidate_id = ?", (candidate_id,))
    if row is None or row["status"] != "accepted":
        raise CandidateError("only a pending candidate can be accepted")
    return {"candidate_id": candidate_id, "status": "accepted"}
