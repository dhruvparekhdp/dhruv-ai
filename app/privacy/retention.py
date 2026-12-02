"""Which rows a retention job may delete. Episodes outlive the turns they cite."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

DAYS = {
    "agent_trajectories": 365,
    "device_reports": 90,
    "mood_checkins": 365,
    "documents": None,
    "episodes": None,
}


def due(*, store: str, created_at: datetime, now: datetime) -> bool:
    """True when the row is older than its rule. A store kept until deleted is never due."""
    limit = DAYS[store]
    if limit is None:
        return False
    return created_at <= now - timedelta(days=limit)


def after_source_deleted(episode: dict[str, Any]) -> dict[str, Any]:
    """Keep the episode and say its sources were deleted."""
    kept = dict(episode)
    kept["stale"] = True
    kept["sources"] = "deleted"
    return kept
