"""Health signals are off until the owner opts in. Absence is not a reading."""

from __future__ import annotations

import os


def health_signals_enabled() -> bool:
    return os.environ.get("JARVIS_HEALTH_SIGNALS", "").strip().lower() in {"1", "true", "yes", "on"}


def reading_or_unconfigured(value: str | None) -> dict[str, str]:
    if not health_signals_enabled():
        return {"status": "unconfigured", "detail": "health signals are off"}
    if not value:
        return {"status": "missing", "detail": "no reading was reported"}
    return {"status": "ok", "value": value}
