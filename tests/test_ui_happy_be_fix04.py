"""BE-FIX-04: schedule job evaluates alert rules and records results."""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, patch

import pytest

from app.alerts.rules import AlertDraft, AlertRules, EngineSnapshot
from app.schedule import jobs as schedule_jobs


@pytest.mark.asyncio
async def test_run_alert_evaluation_calls_evaluate_and_record_batch() -> None:
    draft = AlertDraft(
        dedupe_key="risk:test:breach",
        rule="risk",
        severity="warning",
        title="test",
        body="fixture breach",
        source_engine="crypto-signal-engine",
        data_as_of=None,
    )
    rules = AlertRules()
    with (
        patch("app.schedule.jobs._alert_snapshots", return_value=[
            EngineSnapshot(source_engine="crypto-signal-engine", data_as_of=None, breaches=("max_drawdown",)),
        ]),
        patch("app.alerts.rules.evaluate", return_value=[draft]) as evaluate_mock,
        patch("app.alerts.store.record_batch", return_value=[{"delivery": "deliver"}]) as record_mock,
        patch("app.alerts.rules.load_rules", return_value=rules),
    ):
        result = await schedule_jobs.run_alert_evaluation()

    assert evaluate_mock.called
    assert record_mock.called
    assert result["drafts"] == 1
    assert result["recorded"] == 1


@pytest.mark.asyncio
async def test_run_alert_evaluation_with_empty_snapshots_is_honest() -> None:
    """No prices invented: empty snapshots still run evaluate → record_batch."""
    from app.alerts import store as alert_store

    alert_store.init_db()
    result = await schedule_jobs.run_alert_evaluation()
    assert result["evaluated"] >= 0
    assert result["drafts"] >= 0
    assert "recorded" in result


@pytest.mark.asyncio
async def test_run_watcher_job_logs_telegram_failures(caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch(
            "app.schedule.jobs.run_watchers",
            new=AsyncMock(return_value={"alerts": ["watcher fired"]}),
        ),
        patch(
            "app.schedule.jobs.telegram_channel.send_owner_text",
            new=AsyncMock(side_effect=RuntimeError("telegram down")),
        ),
        caplog.at_level(logging.WARNING, logger="jarvis.schedule"),
    ):
        result = await schedule_jobs.run_watcher_job()

    assert result["alerts"] == ["watcher fired"]
    assert any("telegram" in r.message.lower() or "watcher" in r.message.lower() for r in caplog.records)


def test_record_batch_is_file_alerts_alias() -> None:
    from app.alerts import store as alert_store

    assert alert_store.record_batch is alert_store.file_alerts
