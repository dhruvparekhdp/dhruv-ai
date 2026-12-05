"""Dated episode summaries. Raw trajectories stay the detailed record.

Canonical owner of the `episodes` table. Continuity day/week summaries live in
`continuity_episodes` via `app/continuity/episodes.py` (D-058).
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from app.brain import candidates
from app.core.db import ddl_types, execute, execute_script, fetch_all, fetch_one, get_conn
from app.core.telemetry import telemetry

_MAX_SUMMARY = 2_000


def init_db() -> None:
    t = ddl_types()
    script = """
    CREATE TABLE IF NOT EXISTS episodes (
        episode_id    TEXT PRIMARY KEY,
        source_kind   TEXT NOT NULL,
        source_ref    TEXT NOT NULL,
        source_ids    TEXT NOT NULL,
        source_hash   TEXT NOT NULL,
        started_at    TEXT NOT NULL,
        ended_at      TEXT NOT NULL,
        summary       TEXT NOT NULL,
        confidence    REAL NOT NULL,
        status        TEXT NOT NULL,
        source_count  INTEGER NOT NULL,
        supersedes    TEXT NOT NULL DEFAULT '',
        created_at    {ts} NOT NULL
    );
    CREATE UNIQUE INDEX IF NOT EXISTS idx_episode_current
        ON episodes(source_kind, source_ref, source_hash)
        WHERE status = 'active';
    """.format(**t)
    with get_conn() as conn:
        execute_script(conn, script)


def consolidate_session(session_id: str) -> dict[str, Any] | None:
    """Summarise one session. The same trajectory set returns the same episode."""
    turns = telemetry.list_turns(session_id, limit=40)
    if not turns:
        return None
    source_ids = [str(turn["trajectory_id"]) for turn in turns]
    digest = hashlib.sha256("\n".join(source_ids).encode("utf-8")).hexdigest()[:24]
    existing = _active("session", session_id, digest)
    if existing is not None:
        return existing
    previous = _latest("session", session_id)
    summary = _summarise(turns)
    episode_id = f"ep_{uuid.uuid4().hex[:16]}"
    from datetime import UTC, datetime

    created = datetime.now(UTC).isoformat(timespec="microseconds")
    with get_conn() as conn:
        if previous is not None and previous["source_hash"] != digest:
            execute(
                conn,
                "UPDATE episodes SET status = 'superseded' WHERE episode_id = ?",
                (previous["episode_id"],),
            )
        execute(
            conn,
            """
            INSERT INTO episodes (
                episode_id, source_kind, source_ref, source_ids, source_hash,
                started_at, ended_at, summary, confidence, status, source_count,
                supersedes, created_at
            ) VALUES (?, 'session', ?, ?, ?, ?, ?, ?, 0.7, 'active', ?, ?, ?)
            """,
            (
                episode_id, session_id, ",".join(source_ids), digest,
                str(turns[0]["created_at"]), str(turns[-1]["created_at"]),
                summary, len(source_ids),
                "" if previous is None else previous["episode_id"],
                created,
            ),
        )
    _propose_from_turns(turns, episode_id)
    stored = get(episode_id)
    if stored is None:
        return None
    return stored


def consolidate_recent(limit: int = 20) -> dict[str, Any]:
    """Bounded, replay-safe pass over the newest sessions."""
    written = 0
    reused = 0
    for session_id in telemetry.recent_session_ids(limit=limit):
        before = _latest("session", session_id)
        episode = consolidate_session(session_id)
        if episode is None:
            continue
        if before is not None and before["episode_id"] == episode["episode_id"]:
            reused += 1
        else:
            written += 1
    return {"written": written, "reused": reused}


def list_episodes(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = fetch_all(
            conn,
            """
            SELECT * FROM episodes WHERE status != 'deleted'
            ORDER BY ended_at DESC, episode_id DESC LIMIT ?
            """,
            (limit,),
        )
    return [_clean(row) for row in rows]


def get(episode_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT * FROM episodes WHERE episode_id = ?", (episode_id,))
    return _clean(row) if row else None


def delete(episode_id: str) -> bool:
    """Hide the summary. The trajectories it cites are not removed."""
    row = get(episode_id)
    if row is None or row["status"] == "deleted":
        return False
    with get_conn() as conn:
        execute(
            conn, "UPDATE episodes SET status = 'deleted' WHERE episode_id = ?", (episode_id,)
        )
    return True


def _summarise(turns: list[dict[str, Any]]) -> str:
    first = str(turns[0].get("user") or "").strip().replace("\n", " ")
    last = str(turns[-1].get("assistant") or "").strip().replace("\n", " ")
    text = (
        f"{len(turns)} turn(s). Started with: {first[:240]}. "
        f"Latest reply: {last[:240]}."
    )
    return text[:_MAX_SUMMARY]


def _propose_from_turns(turns: list[dict[str, Any]], episode_id: str) -> None:
    """Preferences noticed while consolidating stay proposals."""
    made = 0
    for turn in turns:
        user = str(turn.get("user") or "")
        if "prefer" not in user.lower() and "i like" not in user.lower():
            continue
        if "remember that" in user.lower():
            continue
        candidates.create(
            value=user[:400],
            candidate_type="preference",
            rationale=f"consolidation:{episode_id}",
            source_trajectory_id=str(turn.get("trajectory_id") or episode_id),
            dedupe_key=f"consolidation:{episode_id}",
            confidence=0.4,
        )
        made += 1
        if made >= 3:
            return


def _active(kind: str, ref: str, digest: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT * FROM episodes
            WHERE source_kind = ? AND source_ref = ? AND source_hash = ? AND status = 'active'
            """,
            (kind, ref, digest),
        )
    return _clean(row) if row else None


def _latest(kind: str, ref: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = fetch_one(
            conn,
            """
            SELECT * FROM episodes
            WHERE source_kind = ? AND source_ref = ? AND status = 'active'
            ORDER BY created_at DESC LIMIT 1
            """,
            (kind, ref),
        )
    return _clean(row) if row else None


def _clean(row: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(row)
    for key in ("started_at", "ended_at", "created_at"):
        if cleaned.get(key) is not None:
            cleaned[key] = str(cleaned[key])
    cleaned["confidence"] = float(cleaned.get("confidence") or 0)
    cleaned["source_ids"] = [
        part for part in str(cleaned.get("source_ids") or "").split(",") if part
    ]
    return cleaned
