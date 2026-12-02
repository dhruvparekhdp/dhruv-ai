"""Recommendations use only the figures the review computed."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


class ReportError(ValueError):
    """The narration used a number the review did not produce."""


def recommend(metrics: dict[str, Any], *, significant: bool) -> list[dict[str, str]]:
    """Insufficient data and noise produce no recommendation."""
    if metrics.get("status") != "ok" or not significant:
        return []
    expectancy = Decimal(str(metrics["expectancy"]))
    kind = "keep" if expectancy >= 0 else "pause"
    return [{"kind": kind, "evidence": "expectancy", "value": str(expectancy)}]


def guard(text: str, allowed: set[str]) -> None:
    """Refuse a narration that introduces a number the tables do not contain."""
    tokens = text.replace(",", " ").split()
    for token in tokens:
        cleaned = token.strip("().%")
        if cleaned.replace(".", "", 1).isdigit() and cleaned not in allowed:
            raise ReportError(f"{cleaned} is not in the review")
