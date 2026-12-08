"""Community moderation keyword classifier (Sprint 68 scaffold)."""

from __future__ import annotations

_LABELS = ("spam", "faq", "complaint", "legal", "other")

_SPAM = ("buy now", "click here", "crypto giveaway", "dm me", "free money")
_FAQ = ("how do i", "where is", "what time", "pricing", "hours")
_COMPLAINT = ("terrible", "angry", "refund", "worst", "disappointed", "broken")
_LEGAL = ("lawyer", "lawsuit", "legal action", "sue", "court", "gdpr")


def classify_engagement(text: str) -> str:
    """Keyword routing — not a model call."""
    lower = (text or "").lower()
    if not lower.strip():
        return "other"
    if any(k in lower for k in _LEGAL):
        return "legal"
    if any(k in lower for k in _COMPLAINT):
        return "complaint"
    if any(k in lower for k in _SPAM):
        return "spam"
    if any(k in lower for k in _FAQ):
        return "faq"
    return "other"


def strike_ladder(strikes: int) -> str:
    """Map strike count to enforcement step."""
    if strikes <= 0:
        return "none"
    if strikes == 1:
        return "warn"
    if strikes == 2:
        return "hide"
    if strikes == 3:
        return "mute"
    return "ban"