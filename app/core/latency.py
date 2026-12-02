"""A turn that passes its budget is reported, not hidden."""

from __future__ import annotations


def budget_status(*, elapsed_ms: int, budget_ms: int) -> dict[str, int | str]:
    if budget_ms <= 0:
        raise ValueError("budget must be positive")
    state = "over" if elapsed_ms > budget_ms else "within"
    return {"status": state, "elapsed_ms": elapsed_ms, "budget_ms": budget_ms}
