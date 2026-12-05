"""One summary per period. A repeat with the same sources does not create another row.

Table: `continuity_episodes` (never `episodes` — that name belongs to
`app/brain/episodes.py`). See D-058.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from app.core.db import execute, fetch_all, fetch_one, get_conn, is_postgres

_TABLE = "continuity_episodes"


class EpisodeError(ValueError):
    """The episode cannot be stored."""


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
        # Prefer renaming a legacy continuity-owned `episodes` table rather than
        # dropping it. Brain owns `episodes` (source_kind); continuity used
        # period_key — only migrate when that marker column is present.
        if (
            not _table_exists(conn, _TABLE)
            and _table_exists(conn, "episodes")
            and _has_column(conn, "episodes", "period_key")
        ):
            conn.execute("ALTER TABLE episodes RENAME TO continuity_episodes")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS continuity_episodes (
                episode_id TEXT PRIMARY KEY,
                period TEXT NOT NULL,
                period_key TEXT NOT NULL UNIQUE,
                starts_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                summary TEXT NOT NULL,
                decisions TEXT NOT NULL,
                open_threads TEXT NOT NULL,
                source_turn_ids TEXT NOT NULL,
                source_mission_ids TEXT NOT NULL,
                source_episode_ids TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                confidence TEXT NOT NULL,
                stale INTEGER NOT NULL,
                superseded_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def _fingerprint(turn_ids: list[str], mission_ids: list[str], episode_ids: list[str]) -> str:
    payload = json.dumps(
        {"episodes": sorted(episode_ids), "missions": sorted(mission_ids), "turns": sorted(turn_ids)},
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "episode_id": row["episode_id"],
        "period": row["period"],
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
        "summary": row["summary"],
        "decisions": json.loads(row["decisions"]),
        "open_threads": json.loads(row["open_threads"]),
        "source_turn_ids": json.loads(row["source_turn_ids"]),
        "source_mission_ids": json.loads(row["source_mission_ids"]),
        "source_episode_ids": json.loads(row["source_episode_ids"]),
        "stale": bool(row["stale"]),
        "confidence": row["confidence"],
    }


def consolidate(
    *,
    period: str,
    starts_at: str,
    ends_at: str,
    summary: str,
    decisions: list[str],
    open_threads: list[str],
    source_turn_ids: list[str],
    source_mission_ids: list[str] | None = None,
    source_episode_ids: list[str] | None = None,
    confidence: str = "recorded",
    sensitivity: str = "normal",
    provider_privacy: str = "private-ok",
) -> dict[str, Any]:
    """Store a summary. The same sources return the existing episode."""
    if period not in {"day", "week"}:
        raise EpisodeError("period must be day or week")
    if sensitivity == "private" and provider_privacy == "public-only":
        raise EpisodeError("private sources are excluded from a public-only summary")
    missions = source_mission_ids or []
    episodes = source_episode_ids or []
    if period == "week" and not episodes:
        raise EpisodeError("a weekly roll-up names its day episodes")
    init_db()
    fingerprint = _fingerprint(source_turn_ids, missions, episodes)
    period_key = f"{period}|{starts_at}"
    with get_conn() as conn:
        if episodes:
            for episode_id in episodes:
                found = fetch_one(
                    conn,
                    "SELECT period FROM continuity_episodes WHERE episode_id = ?",
                    (episode_id,),
                )
                if found is None or found["period"] != "day":
                    raise EpisodeError("a weekly roll-up can only cite a day episode")
        existing = fetch_one(
            conn, "SELECT * FROM continuity_episodes WHERE period_key = ?", (period_key,)
        )
        if existing is not None and existing["fingerprint"] == fingerprint and int(existing["stale"]) == 0:
            return _row(existing)
        episode_id = str(existing["episode_id"]) if existing is not None else f"ep_{uuid.uuid4().hex[:16]}"
        values = (
            episode_id,
            period,
            period_key,
            starts_at,
            ends_at,
            summary,
            json.dumps(decisions),
            json.dumps(open_threads),
            json.dumps(source_turn_ids),
            json.dumps(missions),
            json.dumps(episodes),
            fingerprint,
            confidence,
            0,
            "",
        )
        if existing is None:
            execute(
                conn,
                """INSERT INTO continuity_episodes (
                    episode_id, period, period_key, starts_at, ends_at, summary, decisions,
                    open_threads, source_turn_ids, source_mission_ids, source_episode_ids,
                    fingerprint, confidence, stale, superseded_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                values,
            )
        else:
            execute(
                conn,
                """UPDATE continuity_episodes SET summary = ?, decisions = ?, open_threads = ?,
                    source_turn_ids = ?, source_mission_ids = ?, source_episode_ids = ?,
                    fingerprint = ?, confidence = ?, stale = 0, ends_at = ?
                    WHERE episode_id = ?""",
                (
                    summary,
                    json.dumps(decisions),
                    json.dumps(open_threads),
                    json.dumps(source_turn_ids),
                    json.dumps(missions),
                    json.dumps(episodes),
                    fingerprint,
                    confidence,
                    ends_at,
                    episode_id,
                ),
            )
        stored = fetch_one(conn, "SELECT * FROM continuity_episodes WHERE episode_id = ?", (episode_id,))
    if stored is None:
        raise EpisodeError("the episode was not stored")
    return _row(stored)


def search(query: str) -> list[dict[str, Any]]:
    """Text match over summaries and decisions. The date stays on the row."""
    needle = query.strip().lower()
    if not needle:
        return []
    init_db()
    with get_conn() as conn:
        rows = fetch_all(conn, "SELECT * FROM continuity_episodes")
    found: list[dict[str, Any]] = []
    for row in rows:
        public = _row(row)
        haystack = " ".join([public["summary"], *public["decisions"]]).lower()
        if needle in haystack:
            found.append(public)
    return found


def mark_source_deleted(turn_id: str) -> int:
    """A deleted turn marks every episode that cited it. The row stays."""
    init_db()
    marked = 0
    with get_conn() as conn:
        rows = fetch_all(conn, "SELECT episode_id, source_turn_ids FROM continuity_episodes")
        for row in rows:
            if turn_id in json.loads(row["source_turn_ids"]):
                execute(
                    conn,
                    "UPDATE continuity_episodes SET stale = 1 WHERE episode_id = ?",
                    (row["episode_id"],),
                )
                marked += 1
    return marked
