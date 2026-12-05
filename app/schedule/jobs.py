"""Built-in schedule jobs."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from app.channels import telegram as telegram_channel
from app.todos import reminders as todo_reminders
from app.watchers.runner import run_watchers

log = logging.getLogger("jarvis.schedule")


async def run_reminders() -> dict[str, Any]:
    return await todo_reminders.sweep()


async def run_consolidation() -> dict[str, Any]:
    """Idempotent episode summaries. No model call."""
    from app.brain import episodes

    return episodes.consolidate_recent()


async def run_daily_briefing() -> dict[str, Any]:
    """One factual briefing per local day. Disabled unless JARVIS_BRIEFING is on."""
    from app.alerts import briefing

    return await briefing.deliver()


def _alert_snapshots() -> list[Any]:
    """Snapshots available for rule evaluation.

    Without a live trading feed there are no prices to invent. Empty
    EngineSnapshots still exercise evaluate → record_batch so the inbox path
    is real rather than dead code.
    """
    from app.alerts.rules import EngineSnapshot

    return [
        EngineSnapshot(source_engine="crypto-signal-engine", data_as_of=None),
        EngineSnapshot(source_engine="nse-trade", data_as_of=None),
    ]


async def run_alert_evaluation() -> dict[str, Any]:
    """Evaluate alert rules against available snapshots and record drafts."""
    from app.alerts import store as alert_store
    from app.alerts.rules import evaluate, load_rules

    rules = load_rules()
    now = datetime.now(UTC)
    snapshots = _alert_snapshots()
    drafts: list[Any] = []
    for snapshot in snapshots:
        drafts.extend(evaluate(snapshot, rules, now))
    written = alert_store.record_batch(drafts, rules, now)

    delivered = 0
    for row in written:
        if row.get("delivery") != "deliver" or not row.get("title"):
            continue
        delivered += 1
        text = f"{row.get('severity', 'info').upper()}: {row['title']}\n{row.get('body', '')}"
        try:
            await telegram_channel.send_owner_text(text.strip())
        except Exception:
            # Channel outage must not kill the job.
            log.warning("failed to send trading alert via Telegram", exc_info=True)

    return {
        "evaluated": len(snapshots),
        "drafts": len(drafts),
        "recorded": len(written),
        "delivered": delivered,
    }


async def run_watcher_job() -> dict[str, Any]:
    result = await run_watchers()
    for alert in result.get("alerts", []):
        try:
            await telegram_channel.send_owner_text(alert)
        except Exception:
            # Channel outage must not kill the job.
            log.warning("failed to send watcher alert via Telegram", exc_info=True)
    return result
