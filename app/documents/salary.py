"""Salary totals from reviewed fields. Every figure is a decimal string."""

from __future__ import annotations

import itertools
from decimal import Decimal, InvalidOperation
from typing import Any


class SalaryError(ValueError):
    """A slip does not add up."""


def _money(value: object, label: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise SalaryError(f"{label} is not a decimal") from exc
    if not number.is_finite():
        raise SalaryError(f"{label} is not a decimal")
    return number


def compute(slips: list[dict[str, Any]]) -> dict[str, Any]:
    """Per month, then totals, month-to-month deltas, and averages."""
    if not slips:
        raise SalaryError("there are no slips")
    months: list[dict[str, str]] = []
    gross_total = Decimal(0)
    net_total = Decimal(0)
    for slip in slips:
        gross = _money(slip.get("gross"), "gross")
        deductions = _money(slip.get("deductions"), "deductions")
        net = _money(slip.get("net"), "net")
        if gross - deductions != net:
            raise SalaryError(f"{slip.get('month')} does not add up")
        months.append(
            {
                "month": str(slip.get("month") or ""),
                "gross": str(gross),
                "deductions": str(deductions),
                "net": str(net),
            }
        )
        gross_total += gross
        net_total += net
    count = Decimal(len(months))
    deltas: list[dict[str, str]] = []
    for previous, current in itertools.pairwise(months):
        deltas.append(
            {
                "from": previous["month"],
                "to": current["month"],
                "net": str(Decimal(current["net"]) - Decimal(previous["net"])),
            }
        )
    return {
        "months": months,
        "gross_total": str(gross_total),
        "net_total": str(net_total),
        "net_average": str((net_total / count).quantize(Decimal("0.01"))),
        "deltas": deltas,
    }
