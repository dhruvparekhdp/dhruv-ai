"""Market-hours gating, a transparent move score, and an advisory with no order fields."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from app.core.timefmt import IST

_OPEN = (9, 0)
_CLOSE = (15, 30)
_COOLDOWN = timedelta(hours=2)
_ORDER_FIELDS = {"side", "quantity", "order_type", "limit_price"}

RELATED = {
    "BTCUSDT": {"country": "crypto", "sector": "crypto"},
    "RELIANCE": {"country": "IN", "sector": "energy"},
}


def nse_open(moment: datetime) -> bool:
    """Weekday session from 09:00 through 15:30 IST, including pre-open."""
    if moment.tzinfo is None:
        raise ValueError("market time must be timezone-aware")
    local = moment.astimezone(IST)
    if local.weekday() >= 5:
        return False
    start = local.replace(hour=_OPEN[0], minute=_OPEN[1], second=0, microsecond=0)
    end = local.replace(hour=_CLOSE[0], minute=_CLOSE[1], second=0, microsecond=0)
    return start <= local <= end


def price_signal(*, last: str | None, atr: str | None) -> dict[str, str]:
    """A missing or stale input is reported. It is not treated as a quiet market."""
    if not last or not atr or Decimal(atr) <= 0:
        return {"status": "unavailable", "detail": "price or ATR is missing"}
    ratio = (Decimal(last) / Decimal(atr)).quantize(Decimal("0.01"))
    return {"status": "ok", "atr_multiple": str(ratio)}


def move_score(rules: list[str]) -> dict[str, Any]:
    """Each fired rule adds weight. The score names the rules."""
    weights = {"price_atr_2_5x": Decimal("0.4"), "volume_spike_3x": Decimal("0.3"), "event_l4": Decimal("0.3")}
    fired = [rule for rule in rules if rule in weights]
    score = sum((weights[rule] for rule in fired), Decimal(0))
    return {"move_score": str(score), "rules_fired": fired, "direction": "unclear" if not fired else "down"}


def cooled(last_at: datetime | None, now: datetime, *, previous: str, current: str) -> bool:
    """One advisory per instrument per two hours, unless the score jumps by 0.15."""
    if last_at is None:
        return False
    if Decimal(current) - Decimal(previous) >= Decimal("0.15"):
        return False
    return now - last_at < _COOLDOWN


def advisory(*, instrument: str, score: dict[str, Any], evidence: list[dict[str, str]]) -> dict[str, Any]:
    """The payload an engine may ignore. It has no order instruction."""
    body = {
        "instrument": instrument,
        "direction": score["direction"],
        "move_score": score["move_score"],
        "rules_fired": score["rules_fired"],
        "evidence": evidence,
        "related": RELATED.get(instrument, {}),
    }
    if _ORDER_FIELDS & set(body):
        raise ValueError("an advisory cannot carry an order")
    return body


def proposal_from_advisory(*, tapped: bool) -> dict[str, str]:
    """A trade proposal exists only after the owner asks for one."""
    if not tapped:
        return {"status": "not_requested"}
    return {"status": "proposed", "book": "paper"}
