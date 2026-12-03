"""Times people read are in India. Times in the database stay UTC."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

# Server-written instants. Due times are a separate clock (D-035): a naive
# due value is already Asia/Kolkata and must not be shifted again.
_UTC_KEYS = ("created_at", "updated_at", "accessed_at", "completed_at", "expires_at")


def format_ist(moment: datetime) -> str:
    """Render a UTC instant as an IST date and time."""
    if moment.tzinfo is None:
        raise ValueError("format_ist requires a timezone")
    local = moment.astimezone(IST)
    return local.strftime("%Y-%m-%d %H:%M IST")


def show_ist(value: object) -> str:
    """Format one stored instant for a person. Unparseable text is returned as-is."""
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return format_ist(moment)
    text = str(value).strip()
    if not text:
        return text
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return format_ist(parsed)


def present_times(row: dict[str, Any]) -> dict[str, Any]:
    """Copy a record and render its server timestamps in IST."""
    shown = dict(row)
    for key in _UTC_KEYS:
        if shown.get(key):
            shown[key] = show_ist(shown[key])
    return shown
