"""Deterministic pre-trade checks. The model does not decide the verdict."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any


class ProposalError(ValueError):
    """The proposal is not a valid order for that instrument."""


@dataclass(frozen=True)
class Check:
    id: str
    status: str
    value: str
    limit: str
    explanation_key: str


def _decimal(value: object, label: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ProposalError(f"{label} is not a decimal") from exc
    if not number.is_finite():
        raise ProposalError(f"{label} is not a decimal")
    return number


def validate_proposal(raw: dict[str, Any], *, tick_size: str, lot_size: str) -> dict[str, str]:
    """Accept a proposal only when quantity and price match the instrument."""
    required = ("engine", "book", "instrument", "side", "quantity", "order_type", "origin")
    missing = [key for key in required if not str(raw.get(key) or "").strip()]
    if missing:
        raise ProposalError(f"missing {', '.join(missing)}")
    if raw["engine"] not in {"crypto", "nse"} or raw["book"] not in {"paper", "live"}:
        raise ProposalError("engine or book is not recognised")
    if raw["side"] not in {"buy", "sell"}:
        raise ProposalError("side must be buy or sell")
    quantity = _decimal(raw["quantity"], "quantity")
    lot = _decimal(lot_size, "lot_size")
    if quantity <= 0 or lot <= 0 or quantity % lot != 0:
        raise ProposalError("quantity is not a multiple of the lot size")
    if raw.get("limit_price") not in (None, ""):
        price = _decimal(raw["limit_price"], "limit_price")
        tick = _decimal(tick_size, "tick_size")
        if tick <= 0 or price % tick != 0:
            raise ProposalError("limit price is not a multiple of the tick size")
    return {key: str(raw.get(key) or "") for key in (*required, "limit_price", "stop", "leverage")}


def size_check(*, notional: str, cap: str) -> Check:
    value = _decimal(notional, "notional")
    limit = _decimal(cap, "cap")
    status = "ok" if value <= limit else "block"
    return Check("size", status, str(value), str(limit), "size_vs_cap")


def verdict(
    checks: list[Check],
    *,
    book: str,
    price_stale: bool,
    kill_switch: bool,
    leveraged: bool,
    has_stop: bool,
) -> dict[str, Any]:
    """Any block wins. Live stale data, a kill switch, and a bare leveraged order always block."""
    hard: list[Check] = []
    if kill_switch:
        hard.append(Check("kill_switch", "block", "on", "off", "kill_switch"))
    if book == "live" and price_stale:
        hard.append(Check("freshness", "block", "stale", "fresh", "live_price_stale"))
    if book == "live" and leveraged and not has_stop:
        hard.append(Check("stop", "block", "missing", "required", "leveraged_live_needs_stop"))
    combined = [*checks, *hard]
    if any(item.status == "block" for item in combined):
        outcome = "block"
    elif any(item.status == "warn" for item in combined):
        outcome = "warn"
    else:
        outcome = "ok"
    payload = {
        "version": 1,
        "verdict": outcome,
        "checks": [item.__dict__ for item in combined],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    payload["report_hash"] = hashlib.sha256(encoded).hexdigest()
    return payload
