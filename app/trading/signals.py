"""Price moves computed here. A missing price is not a move."""

from __future__ import annotations

from decimal import Decimal


def move(*, last: str | None, previous: str | None, threshold: str = "0.03") -> dict[str, str]:
    if not last or not previous:
        return {"status": "unavailable", "detail": "a price is missing"}
    start = Decimal(previous)
    if start == 0:
        return {"status": "unavailable", "detail": "the previous price is zero"}
    change = (Decimal(last) - start) / start
    status = "alert" if abs(change) >= Decimal(threshold) else "quiet"
    return {"status": status, "change": str(change.quantize(Decimal("0.0001")))}
