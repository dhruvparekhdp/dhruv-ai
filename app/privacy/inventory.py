"""Tell the owner what Jarvis stores. A missing store is reported, not invented."""

from __future__ import annotations

from typing import Any

from app.core.db import fetch_one, get_conn, is_postgres

_COUNT = {
    "agent_trajectories": "SELECT COUNT(*) AS n FROM agent_trajectories",
    "memory_entries": "SELECT COUNT(*) AS n FROM memory_entries",
    "device_reports": "SELECT COUNT(*) AS n FROM device_reports",
    "mood_checkins": "SELECT COUNT(*) AS n FROM mood_checkins",
    "agent_messages": "SELECT COUNT(*) AS n FROM agent_messages",
    "episodes": "SELECT COUNT(*) AS n FROM episodes",
    "documents": "SELECT COUNT(*) AS n FROM documents",
}

RETENTION = {
    "agent_trajectories": "365 days",
    "memory_entries": "until deleted",
    "device_reports": "90 days",
    "mood_checkins": "365 days",
    "agent_messages": "until the mission is deleted",
    "episodes": "until deleted",
    "documents": "until deleted",
}


def _exists(conn: Any, table: str) -> bool:
    if is_postgres():
        row = fetch_one(
            conn,
            "SELECT 1 AS n FROM information_schema.tables WHERE table_name = ?",
            (table,),
        )
    else:
        row = fetch_one(
            conn,
            "SELECT 1 AS n FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        )
    return row is not None


def inventory() -> list[dict[str, Any]]:
    """Counts for stores that exist. Stores that are not built yet say so."""
    found: list[dict[str, Any]] = []
    with get_conn() as conn:
        for table, rule in RETENTION.items():
            if not _exists(conn, table):
                found.append(
                    {
                        "store": table,
                        "present": False,
                        "count": None,
                        "retention": rule,
                    }
                )
                continue
            row = fetch_one(conn, _COUNT[table])
            count = 0 if row is None else int(row["n"])
            found.append(
                {
                    "store": table,
                    "present": True,
                    "count": count,
                    "retention": rule,
                }
            )
    return found
