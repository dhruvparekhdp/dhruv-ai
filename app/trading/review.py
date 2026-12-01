"""Paper-strategy figures. A small sample and a mixed currency are not a result."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


class ReviewError(ValueError):
    """The trade set cannot be reviewed as one book."""


def review(trades: list[dict[str, str]], *, minimum: int = 30) -> dict[str, Any]:
    """Expectancy, profit factor and drawdown for one currency and one book."""
    if len(trades) < minimum:
        return {"status": "insufficient", "trades": str(len(trades)), "recommendations": []}
    currencies = {trade["currency"] for trade in trades}
    books = {trade["book"] for trade in trades}
    if len(currencies) != 1 or len(books) != 1:
        raise ReviewError("a review cannot mix currencies or books")
    pnls = [Decimal(trade["pnl"]) for trade in trades]
    wins = [item for item in pnls if item > 0]
    losses = [item for item in pnls if item < 0]
    expectancy = (sum(pnls, Decimal(0)) / Decimal(len(pnls))).quantize(Decimal("0.0001"))
    loss_sum = abs(sum(losses, Decimal(0)))
    factor = "inf" if loss_sum == 0 else str((sum(wins, Decimal(0)) / loss_sum).quantize(Decimal("0.0001")))
    equity = Decimal(0)
    peak = Decimal(0)
    drawdown = Decimal(0)
    for pnl in pnls:
        equity += pnl
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return {
        "status": "ok",
        "currency": next(iter(currencies)),
        "book": next(iter(books)),
        "trades": str(len(trades)),
        "expectancy": str(expectancy),
        "profit_factor": factor,
        "max_drawdown": str(drawdown),
        "recommendations": [],
    }
