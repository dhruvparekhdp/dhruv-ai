"""Email deliverability scaffold (Sprint 60)."""

from __future__ import annotations

from typing import Any

_suppression: set[str] = set()


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def suppress(email: str, *, reason: str = "bounce") -> None:
    """Add an address to the suppression set."""
    addr = normalize_email(email)
    if addr:
        _suppression.add(addr)


def is_suppressed(email: str) -> bool:
    return normalize_email(email) in _suppression


def clear_suppression() -> None:
    _suppression.clear()


def scorecard(domain: str) -> dict[str, Any]:
    """Stub domain scorecard — honest placeholder until DNS/DMARC probes exist."""
    name = (domain or "").strip().lower()
    if not name:
        return {"status": "unavailable", "reason": "domain required"}
    return {
        "status": "stub",
        "domain": name,
        "dmarc": "unknown",
        "reputation": "unknown",
        "daily_cap_multiplier": 1.0,
        "note": "live deliverability probes not configured",
    }