"""Deterministic lead scoring for fixtures."""

from __future__ import annotations

from typing import Any

_STAGE_POINTS = {
    "new": 10,
    "qualified": 35,
    "proposal": 55,
    "won": 90,
    "lost": 0,
}


def lead_score(lead: dict[str, Any]) -> int:
    """Score a lead dict 0–100 from stage, value, and engagement signals."""
    stage = str(lead.get("stage") or "new").lower()
    score = _STAGE_POINTS.get(stage, 5)
    value_cents = lead.get("value_cents")
    if isinstance(value_cents, int) and value_cents > 0:
        if value_cents >= 1_000_000:
            score += 25
        elif value_cents >= 100_000:
            score += 15
        else:
            score += 5
    if lead.get("contact_email"):
        score += 5
    if lead.get("source"):
        score += 3
    if lead.get("repeat_client"):
        score += 10
    return max(0, min(100, score))