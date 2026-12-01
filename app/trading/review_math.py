"""Paper-strategy figures that stay silent when the sample is too small."""

from __future__ import annotations

from decimal import Decimal


def win_rate(*, wins: int, trades: int, minimum: int = 30) -> dict[str, str]:
    """A rate from a tiny sample is not a result."""
    if trades < minimum:
        return {"status": "insufficient", "trades": str(trades), "minimum": str(minimum)}
    rate = (Decimal(wins) / Decimal(trades)).quantize(Decimal("0.0001"))
    return {"status": "ok", "win_rate": str(rate), "trades": str(trades)}
