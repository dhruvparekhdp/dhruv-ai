"""Times people read are in India. Times in the database stay UTC."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def format_ist(moment: datetime) -> str:
    """Render a UTC instant as an IST date and time."""
    if moment.tzinfo is None:
        raise ValueError("format_ist requires a timezone")
    local = moment.astimezone(IST)
    return local.strftime("%Y-%m-%d %H:%M IST")
