"""Validate a case before it can be stored or graded."""

from __future__ import annotations

from typing import Any

_REQUIRED = (
    "id",
    "domain",
    "language",
    "question",
    "rubric",
    "must_call",
    "must_not",
    "reference_answer",
    "author",
    "reviewed",
    "holdout",
)


def problems(case: dict[str, Any]) -> list[str]:
    """Missing rubric, domain, or holdout fields. An empty list means the case is usable."""
    found = [
        f"missing {key}"
        for key in _REQUIRED
        if key not in case or case[key] in ("", None, [])
    ]
    if "holdout" in case and not isinstance(case["holdout"], bool):
        found.append("holdout must be true or false")
    if "reviewed" in case and not isinstance(case["reviewed"], bool):
        found.append("reviewed must be true or false")
    return found


def training_export(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Holdout cases never enter a training or few-shot set."""
    exported: list[dict[str, Any]] = []
    for case in cases:
        if problems(case):
            continue
        if case["holdout"] or not case["reviewed"]:
            continue
        exported.append(case)
    return exported
