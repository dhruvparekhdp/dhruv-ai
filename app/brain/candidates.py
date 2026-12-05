"""Reviewable memory proposals. Extraction does not write a fact.

Canonical owner of the `memory_candidates` table. Continuity location
proposals use `continuity_memory_candidates` (D-058).
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from app.core.db import ddl_types, execute, execute_script, fetch_all, fetch_one, get_conn
from app.memory import store as memory_store
from app.memory.secrets import secret_label

_REMEMBER = re.compile(r"(?i)\bremember that\s+(.+)")
_PRIVATE = re.compile(
    r"(?i)\b(diagnos\w*|medication|therapy|depressed|suicidal|salary|bank account|"
    r"my partner|dating)\b"
)
_PREFERENCE = re.compile(r"(?i)\b(prefer|i like|i don't like|i do not like)\b")
_HYPOTHESIS = re.compile(r"(?i)\b(maybe|i think|might)\b")
_STATUSES = frozenset({"proposed", "accepted", "rejected", "corrected"})


class CandidateError(ValueError):
    """A proposal the store will not keep or transition."""


def init_db() -> None:
    t = ddl_types()
    script = """
    CREATE TABLE IF NOT EXISTS memory_candidates (
        candidate_id   TEXT PRIMARY KEY,
        status         TEXT NOT NULL,
        scope          TEXT NOT NULL,
        mem_key        TEXT NOT NULL,
        value          TEXT NOT NULL,
        candidate_type TEXT NOT NULL,
        confidence     REAL NOT NULL,
        sensitivity    TEXT NOT NULL,
        rationale      TEXT NOT NULL,
        source_trajectory_id TEXT NOT NULL DEFAULT '',
        entry_id       TEXT NOT NULL DEFAULT '',
        created_at     {ts} NOT NULL
    );
    """.format(**t)
    with get_conn() as conn:
        execute_script(conn, script)


def propose_from_user(prompt: str, trajectory_id: str) -> str:
    """Turn an explicit 'remember that' into a proposal. Returns '' when nothing qualifies."""
    match = _REMEMBER.search(prompt or "")
    if match is None:
        return ""
    value = match.group(1).strip().rstrip(".")
    if not value or len(value) > 500:
        return ""
    if secret_label("note", value):
        return ""
    sensitivity = "private" if _PRIVATE.search(value) else "normal"
    if _HYPOTHESIS.search(value):
        kind = "hypothesis"
    elif _PREFERENCE.search(value):
        kind = "preference"
    else:
        kind = "fact"
    row = create(
        value=value,
        candidate_type=kind,
        sensitivity=sensitivity,
        rationale="The user asked to remember this. It is not a fact until accepted.",
        source_trajectory_id=trajectory_id,
        confidence=0.6 if kind == "hypothesis" else 0.8,
    )
    return str(row["candidate_id"])


def create(
    *,
    value: str,
    candidate_type: str,
    sensitivity: str = "normal",
    rationale: str,
    source_trajectory_id: str = "",
    confidence: float = 0.5,
    scope: str = "user",
    mem_key: str = "",
    dedupe_key: str = "",
) -> dict[str, Any]:
    if candidate_type not in {"fact", "preference", "hypothesis"}:
        raise CandidateError("candidate_type must be fact, preference, or hypothesis")
    memory_store.validate_sensitivity(sensitivity)
    text = value.strip()
    if not text:
        raise CandidateError("value must not be empty")
    if secret_label(mem_key or "note", text):
        raise CandidateError("secrets are not kept")
    key = mem_key or _key_for(text)
    if dedupe_key:
        existing = _by_rationale_source(dedupe_key, source_trajectory_id)
        if existing is not None:
            return existing
    candidate_id = f"memc_{uuid.uuid4().hex[:16]}"
    from datetime import UTC, datetime

    created = datetime.now(UTC).isoformat(timespec="microseconds")
    with get_conn() as conn:
        execute(
            conn,
            """
            INSERT INTO memory_candidates (
                candidate_id, status, scope, mem_key, value, candidate_type,
                confidence, sensitivity, rationale, source_trajectory_id, entry_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?)
            """,
            (
                candidate_id, "proposed", scope, key, text, candidate_type,
                confidence, sensitivity, rationale, source_trajectory_id, created,
            ),
        )
    row = get(candidate_id)
    if row is None:
        raise CandidateError("candidate was not stored")
    return row


def _key_for(value: str) -> str:
    words = re.findall(r"[a-z0-9]+", value.lower())
    slug = "_".join(words[:6]) or "note"
    return slug[:80]


def _by_rationale_source(dedupe_key: str, source: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT * FROM memory_candidates
            WHERE rationale = ? AND source_trajectory_id = ?
            ORDER BY created_at DESC LIMIT 1
            """,
            (dedupe_key, source),
        )
    return _clean(row) if row else None


def list_open(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            """
            SELECT * FROM memory_candidates
            WHERE status = 'proposed'
            ORDER BY created_at DESC, candidate_id DESC LIMIT ?
            """,
            (limit,),
        )
    return [_clean(row) for row in rows]


def get(candidate_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn, "SELECT * FROM memory_candidates WHERE candidate_id = ?", (candidate_id,)
        )
    return _clean(row) if row else None


def accept(candidate_id: str) -> dict[str, Any]:
    row = _require(candidate_id, {"proposed", "corrected"})
    entry = memory_store.write(
        row["scope"],
        row["mem_key"],
        row["value"],
        source="user",
        source_ref=candidate_id,
        confidence=float(row["confidence"]),
        sensitivity=row["sensitivity"],
    )
    _set_status(candidate_id, "accepted", entry_id=entry["entry_id"])
    updated = get(candidate_id)
    if updated is None:
        raise CandidateError("candidate disappeared")
    return updated


def reject(candidate_id: str) -> dict[str, Any]:
    _require(candidate_id, {"proposed"})
    _set_status(candidate_id, "rejected")
    updated = get(candidate_id)
    if updated is None:
        raise CandidateError("candidate disappeared")
    return updated


def correct(candidate_id: str, value: str) -> dict[str, Any]:
    row = _require(candidate_id, {"proposed", "accepted"})
    text = value.strip()
    if not text:
        raise CandidateError("value must not be empty")
    if secret_label(row["mem_key"], text):
        raise CandidateError("secrets are not kept")
    with get_conn() as conn:
        execute(
            conn,
            "UPDATE memory_candidates SET value = ?, status = 'corrected' WHERE candidate_id = ?",
            (text, candidate_id),
        )
    if row["entry_id"]:
        memory_store.update_by_id(row["entry_id"], text)
    updated = get(candidate_id)
    if updated is None:
        raise CandidateError("candidate disappeared")
    return updated


def delete(candidate_id: str) -> bool:
    row = get(candidate_id)
    if row is None:
        return False
    if row["entry_id"]:
        memory_store.delete_by_id(row["entry_id"])
    with get_conn() as conn:
        execute(conn, "DELETE FROM memory_candidates WHERE candidate_id = ?", (candidate_id,))
    return True


def _require(candidate_id: str, statuses: set[str]) -> dict[str, Any]:
    row = get(candidate_id)
    if row is None:
        raise CandidateError("unknown candidate")
    if row["status"] not in statuses:
        raise CandidateError(f"cannot change a candidate that is {row['status']}")
    return row


def _set_status(candidate_id: str, status: str, entry_id: str = "") -> None:
    if status not in _STATUSES:
        raise CandidateError("unknown status")
    with get_conn() as conn:
        if entry_id:
            execute(
                conn,
                "UPDATE memory_candidates SET status = ?, entry_id = ? WHERE candidate_id = ?",
                (status, entry_id, candidate_id),
            )
        else:
            execute(
                conn,
                "UPDATE memory_candidates SET status = ? WHERE candidate_id = ?",
                (status, candidate_id),
            )


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(row)
    if cleaned.get("created_at") is not None:
        cleaned["created_at"] = str(cleaned["created_at"])
    cleaned["confidence"] = float(cleaned.get("confidence") or 0)
    return cleaned
