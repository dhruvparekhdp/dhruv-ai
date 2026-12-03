"""One physical schema for tables that two packages used to create.

`app/brain/` and `app/continuity/` both issued `CREATE TABLE IF NOT EXISTS`
for `episodes` and `memory_candidates`. The second call was a no-op, so
whichever package ran first left columns the other package then queried.
D-059: brain owns the canonical columns; continuity's period roll-ups and
pending facts are extra columns on that same table. An old database is
rebuilt once, copying every column both sides already had.
"""

from __future__ import annotations

from typing import Any

from app.core.db import ddl_types, execute, fetch_all, get_conn, is_postgres

_EPISODE_REAL = "confidence"


def _column_types(conn: Any, table: str) -> dict[str, str]:
    if is_postgres():
        rows = fetch_all(
            conn,
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = ?
            """,
            (table,),
        )
        return {str(row["column_name"]): str(row["data_type"]) for row in rows}
    rows = fetch_all(conn, f"PRAGMA table_info({table})")
    return {str(row["name"]): str(row["type"]) for row in rows}


def _is_real(declared: str) -> bool:
    text = declared.lower()
    return any(token in text for token in ("real", "float", "double"))


def _episodes_sql() -> str:
    ts = ddl_types()["ts"]
    return f"""
    CREATE TABLE episodes__canon (
        episode_id TEXT PRIMARY KEY,
        source_kind TEXT NOT NULL DEFAULT '',
        source_ref TEXT NOT NULL DEFAULT '',
        source_ids TEXT NOT NULL DEFAULT '',
        source_hash TEXT NOT NULL DEFAULT '',
        started_at TEXT NOT NULL DEFAULT '',
        ended_at TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        confidence REAL NOT NULL DEFAULT 0,
        confidence_label TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT '',
        source_count INTEGER NOT NULL DEFAULT 0,
        supersedes TEXT NOT NULL DEFAULT '',
        period TEXT NOT NULL DEFAULT '',
        period_key TEXT,
        starts_at TEXT NOT NULL DEFAULT '',
        ends_at TEXT NOT NULL DEFAULT '',
        decisions TEXT NOT NULL DEFAULT '[]',
        open_threads TEXT NOT NULL DEFAULT '[]',
        source_turn_ids TEXT NOT NULL DEFAULT '[]',
        source_mission_ids TEXT NOT NULL DEFAULT '[]',
        source_episode_ids TEXT NOT NULL DEFAULT '[]',
        fingerprint TEXT NOT NULL DEFAULT '',
        stale INTEGER NOT NULL DEFAULT 0,
        superseded_by TEXT NOT NULL DEFAULT '',
        created_at {ts} NOT NULL
    )
    """


_EPISODE_COLUMNS = (
    "episode_id",
    "source_kind",
    "source_ref",
    "source_ids",
    "source_hash",
    "started_at",
    "ended_at",
    "summary",
    "confidence",
    "confidence_label",
    "status",
    "source_count",
    "supersedes",
    "period",
    "period_key",
    "starts_at",
    "ends_at",
    "decisions",
    "open_threads",
    "source_turn_ids",
    "source_mission_ids",
    "source_episode_ids",
    "fingerprint",
    "stale",
    "superseded_by",
    "created_at",
)


def _episodes_compatible(types: dict[str, str]) -> bool:
    if not types:
        return False
    if any(column not in types for column in _EPISODE_COLUMNS):
        return False
    return _is_real(types.get(_EPISODE_REAL, ""))


def _episode_indexes(conn: Any) -> None:
    # Session rows are the only ones with status 'active'. Period roll-ups use
    # status 'period', so they do not collide on the empty session key.
    execute(
        conn,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_episode_current
        ON episodes(source_kind, source_ref, source_hash)
        WHERE status = 'active'
        """,
    )
    execute(
        conn,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_episode_period_key
        ON episodes(period_key)
        WHERE period_key IS NOT NULL AND period_key <> ''
        """,
    )


def _replace_episodes(conn: Any, copy_sql: str) -> None:
    execute(conn, "DROP TABLE IF EXISTS episodes__canon")
    execute(conn, _episodes_sql())
    execute(conn, copy_sql)
    execute(conn, "DROP TABLE episodes")
    execute(conn, "ALTER TABLE episodes__canon RENAME TO episodes")


def ensure_episodes() -> None:
    """Create or migrate `episodes` so both packages can write it."""
    with get_conn() as conn:
        types = _column_types(conn, "episodes")
        if not types:
            execute(conn, _episodes_sql().replace("episodes__canon", "episodes", 1))
        elif not _episodes_compatible(types):
            if "period" in types and "source_kind" not in types:
                # Continuity stored a word in `confidence`. Keep it as the label.
                _replace_episodes(
                    conn,
                    """
                    INSERT INTO episodes__canon (
                        episode_id, period, period_key, starts_at, ends_at, summary,
                        decisions, open_threads, source_turn_ids, source_mission_ids,
                        source_episode_ids, fingerprint, confidence, confidence_label,
                        stale, superseded_by, created_at
                    )
                    SELECT episode_id, period, period_key, starts_at, ends_at, summary,
                        decisions, open_threads, source_turn_ids, source_mission_ids,
                        source_episode_ids, fingerprint, 0, confidence,
                        stale, superseded_by, created_at
                    FROM episodes
                    """,
                )
            elif "source_kind" in types and "period" not in types:
                _replace_episodes(
                    conn,
                    """
                    INSERT INTO episodes__canon (
                        episode_id, source_kind, source_ref, source_ids, source_hash,
                        started_at, ended_at, summary, confidence, status, source_count,
                        supersedes, created_at
                    )
                    SELECT episode_id, source_kind, source_ref, source_ids, source_hash,
                        started_at, ended_at, summary, confidence, status, source_count,
                        supersedes, created_at
                    FROM episodes
                    """,
                )
            else:
                raise RuntimeError("episodes has an unrecognised shape; refusing to guess a migration")
        _episode_indexes(conn)


def _candidates_sql() -> str:
    ts = ddl_types()["ts"]
    return f"""
    CREATE TABLE memory_candidates__canon (
        candidate_id TEXT PRIMARY KEY,
        status TEXT NOT NULL,
        scope TEXT NOT NULL DEFAULT 'user',
        mem_key TEXT NOT NULL DEFAULT '',
        value TEXT NOT NULL DEFAULT '',
        body TEXT NOT NULL DEFAULT '',
        candidate_type TEXT NOT NULL DEFAULT 'fact',
        confidence REAL NOT NULL DEFAULT 0.5,
        sensitivity TEXT NOT NULL DEFAULT 'normal',
        rationale TEXT NOT NULL DEFAULT '',
        source_trajectory_id TEXT NOT NULL DEFAULT '',
        source_turn_id TEXT NOT NULL DEFAULT '',
        entry_id TEXT NOT NULL DEFAULT '',
        created_at {ts} NOT NULL
    )
    """


_CANDIDATE_COLUMNS = (
    "candidate_id",
    "status",
    "scope",
    "mem_key",
    "value",
    "body",
    "candidate_type",
    "confidence",
    "sensitivity",
    "rationale",
    "source_trajectory_id",
    "source_turn_id",
    "entry_id",
    "created_at",
)


def _candidates_compatible(types: dict[str, str]) -> bool:
    if not types:
        return False
    if any(column not in types for column in _CANDIDATE_COLUMNS):
        return False
    return "confidence" not in types or _is_real(types["confidence"])


def _replace_candidates(conn: Any, copy_sql: str) -> None:
    execute(conn, "DROP TABLE IF EXISTS memory_candidates__canon")
    execute(conn, _candidates_sql())
    execute(conn, copy_sql)
    execute(conn, "DROP TABLE memory_candidates")
    execute(conn, "ALTER TABLE memory_candidates__canon RENAME TO memory_candidates")


def ensure_candidates() -> None:
    """Create or migrate `memory_candidates` so both packages can write it."""
    with get_conn() as conn:
        types = _column_types(conn, "memory_candidates")
        if not types:
            execute(conn, _candidates_sql().replace("memory_candidates__canon", "memory_candidates", 1))
        elif not _candidates_compatible(types):
            if "body" in types and "scope" not in types:
                _replace_candidates(
                    conn,
                    """
                    INSERT INTO memory_candidates__canon (
                        candidate_id, body, value, status, source_turn_id, created_at
                    )
                    SELECT candidate_id, body, body, status, source_turn_id, created_at
                    FROM memory_candidates
                    """,
                )
            elif "scope" in types and "body" not in types:
                _replace_candidates(
                    conn,
                    """
                    INSERT INTO memory_candidates__canon (
                        candidate_id, status, scope, mem_key, value, body, candidate_type,
                        confidence, sensitivity, rationale, source_trajectory_id, entry_id,
                        created_at
                    )
                    SELECT candidate_id, status, scope, mem_key, value, value, candidate_type,
                        confidence, sensitivity, rationale, source_trajectory_id, entry_id,
                        created_at
                    FROM memory_candidates
                    """,
                )
            else:
                raise RuntimeError("memory_candidates has an unrecognised shape; refusing to guess a migration")
