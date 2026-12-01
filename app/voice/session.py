"""One session id per person per IST day. A new conversation asks for a fresh id."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def daily_session_id(when: datetime, *, person: str = "dhruv") -> str:
    """The same IST date yields the same id for every channel."""
    if when.tzinfo is None:
        raise ValueError("session time must be timezone-aware")
    day = when.astimezone(IST).date().isoformat()
    return f"{person}:{day}"


def fresh_session_id(when: datetime, *, person: str = "dhruv", nonce: str) -> str:
    """An explicit new conversation does not reuse the day id."""
    return f"{daily_session_id(when, person=person)}:{nonce}"
