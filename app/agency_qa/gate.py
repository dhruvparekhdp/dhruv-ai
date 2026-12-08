"""Pre-publish content checks."""

from __future__ import annotations

from typing import Any


def qa_content(item: dict[str, Any]) -> list[str]:
    """Return issue codes; empty list means pass."""
    issues: list[str] = []
    body = str(item.get("body") or "")
    if not body.strip():
        issues.append("empty_body")
    if item.get("track_links"):
        if "utm_" not in body and "utm_source" not in body:
            issues.append("missing_utm")
    return issues