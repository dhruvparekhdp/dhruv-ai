"""Portfolio answers. A missing engine is unavailable, not a made-up balance."""

from __future__ import annotations

from typing import Any


def portfolio(*, engine: str, connected: bool, balances: dict[str, str] | None = None) -> dict[str, Any]:
    if not connected or balances is None:
        return {"engine": engine, "status": "unavailable", "balances": None}
    return {"engine": engine, "status": "ok", "balances": balances}
