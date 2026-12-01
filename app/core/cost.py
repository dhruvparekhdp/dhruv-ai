"""Spend the usage ledger already recorded, in one view."""

from __future__ import annotations

from typing import Any


def visible(report: dict[str, Any]) -> dict[str, str]:
    """Surface today's spend and the day budget. This does not call a provider."""
    totals = report.get("today_totals") or {}
    budgets = report.get("budgets") or {}
    return {
        "currency": str(report.get("currency") or "USD"),
        "spent": str(totals.get("cost_usd") or "0.000000"),
        "day_budget": str(budgets.get("day_usd") or ""),
        "status": "visible",
    }
