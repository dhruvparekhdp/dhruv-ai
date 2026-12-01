"""Jobs in a batch run one after another. Cancelling skips the rest."""

from __future__ import annotations

from typing import Any


def start(job_ids: list[str]) -> list[dict[str, str]]:
    rows = [{"id": job_id, "status": "queued"} for job_id in job_ids]
    if rows:
        rows[0]["status"] = "running"
    return rows


def finish_current(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """The running job succeeds and the next queued job starts."""
    updated = [dict(row) for row in rows]
    for index, row in enumerate(updated):
        if row["status"] == "running":
            row["status"] = "succeeded"
            for later in updated[index + 1 :]:
                if later["status"] == "queued":
                    later["status"] = "running"
                    break
            break
    return updated


def cancel(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    updated = [dict(row) for row in rows]
    seen_running = False
    for row in updated:
        if row["status"] == "running":
            row["status"] = "cancelled"
            seen_running = True
        elif seen_running and row["status"] == "queued":
            row["status"] = "skipped"
    return updated


def normalise(trades: list[dict[str, str]]) -> dict[str, str]:
    """Figures labelled as computed here from the trade list."""
    from decimal import Decimal

    pnls = [Decimal(trade["pnl"]) for trade in trades]
    wins = [item for item in pnls if item > 0]
    rate = Decimal(0) if not pnls else (Decimal(len(wins)) / Decimal(len(pnls))).quantize(Decimal("0.0001"))
    return {"source": "jarvis", "trades": str(len(trades)), "win_rate": str(rate)}


def apply_to_settings() -> None:
    """A finished job does not change an engine setting."""
    from app.research.jobs import ResearchRefusedError

    raise ResearchRefusedError("a research result does not change engine settings")


def combined(results: list[dict[str, Any]], *, variants: int) -> dict[str, Any]:
    """One batch report. Twenty or more variants carry a multiple-testing warning."""
    warning = variants >= 20
    return {
        "jobs": [item["id"] for item in results],
        "failures": [item["id"] for item in results if item.get("status") == "failed"],
        "overfitting_warning": warning,
    }
