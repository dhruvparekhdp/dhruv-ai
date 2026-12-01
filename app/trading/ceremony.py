"""The live switch can become ready. Applying it stays refused in this build."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.trading.proposals import LiveRefusedError

COOLDOWN = timedelta(hours=24)


def switch_status(
    *,
    checklist: bool,
    summary: bool,
    step_up: bool,
    requested_at: datetime | None,
    second_step_up: bool,
    now: datetime,
) -> str:
    """Closed until every step exists, then cooldown, then ready. No step is optional."""
    if not (checklist and summary and step_up and second_step_up and requested_at is not None):
        return "closed"
    if now - requested_at < COOLDOWN:
        return "cooldown"
    return "ready"


def apply_switch() -> None:
    """Ready is not live. Turning orders on is a later owner act."""
    raise LiveRefusedError("live trading stays closed in this build")
