"""Daily briefing delivery: once per local day, opt-in, and honest gaps."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.alerts import briefing
from app.alerts.briefing import (
    BriefingInputs,
    ListInput,
    MarketInput,
    PositionsInput,
    SignalsInput,
    TradesInput,
)
from app.schedule import store as schedule_store
from app.todos import store as todo_store
from app.watchers import store as watcher_store

IST = ZoneInfo("Asia/Kolkata")


def _at(hour: int, minute: int) -> datetime:
    return datetime(2026, 11, 6, hour, minute, tzinfo=IST)


def test_current_turn_stays_ahead_of_a_stale_label() -> None:
    inputs = BriefingInputs(
        market=MarketInput(True, "2026-11-06T02:00:00+00:00", text="overview", label="stale"),
        signals=SignalsInput(False, None),
        positions=PositionsInput(False, None),
        trades=TradesInput(False, None),
        generated_at=_at(8, 0),
        todos=ListInput(True, _at(8, 0).isoformat(), lines=("none",)),
        watchers=ListInput(True, None, label="unconfigured"),
    )
    sections = {section.name: section for section in briefing.assemble(inputs)}
    assert sections["market"].text.startswith("stale")
    assert "overview" in sections["market"].text
    assert sections["watchers"].text == "unconfigured"
    assert "100.00" not in sections["market"].render()


def test_briefing_stays_off_until_enabled(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JARVIS_BRIEFING", raising=False)
    result = _run(briefing.deliver(_at(9, 0)))
    assert result["status"] == "disabled"
    assert briefing.latest() is None


def test_one_delivery_survives_quiet_hours_and_a_retry(
    env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JARVIS_BRIEFING", "1")
    monkeypatch.setenv("BRIEFING_TIME", "08:00")
    monkeypatch.setenv("ALERT_QUIET_HOURS", "08:00-09:00")
    sent: list[str] = []

    async def send(text: str) -> bool:
        sent.append(text)
        return True

    quiet = _run(briefing.deliver(_at(8, 30), send))
    assert quiet["status"] == "quiet"
    assert sent == []
    assert briefing.latest() is None

    todo_store.init_db()
    todo_store.add(
        "file taxes",
        "personal",
        due_at=_at(7, 0),
        notes="account 999",
    )
    watcher_store.init_db()
    watcher_store.upsert(name="api", url="http://127.0.0.1/secret-path")
    watcher_store.set_state("api", "up")

    first = _run(briefing.deliver(_at(9, 0), send))
    assert first["status"] == "sent"
    assert first["mission_id"]
    assert len(sent) == 1
    assert "file taxes" in sent[0]
    assert "account 999" not in sent[0]
    assert "api up" in sent[0]
    assert "secret-path" not in sent[0]
    assert "unavailable" in sent[0]
    assert "[market] as_of unknown" in sent[0]

    second = _run(briefing.deliver(_at(18, 0), send))
    assert second["status"] == "not_due"
    assert len(sent) == 1
    row = briefing.latest()
    assert row is not None
    assert row["status"] == "sent"
    assert row["local_date"] == "2026-11-06"


def test_a_failed_send_is_not_retried(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JARVIS_BRIEFING", "1")
    monkeypatch.setenv("BRIEFING_TIME", "08:00")
    monkeypatch.setenv("ALERT_QUIET_HOURS", "22:00-07:00")

    async def fail(text: str) -> bool:
        raise RuntimeError("token-must-not-be-stored")

    failed = _run(briefing.deliver(_at(8, 0), fail))
    assert failed["status"] == "failed"
    row = briefing.latest()
    assert row is not None
    assert row["status"] == "failed"
    assert row["detail"] == "RuntimeError"
    assert "token-must-not-be-stored" not in row["detail"]

    async def send(text: str) -> bool:
        raise AssertionError("already claimed")

    again = _run(briefing.deliver(_at(8, 5), send))
    assert again["status"] == "not_due"


def test_briefing_status_route_and_schedule_job(env: None, client: TestClient) -> None:
    schedule_store.init_db()
    jobs = {row["name"]: row for row in schedule_store.list_jobs()}
    assert jobs["briefing"]["interval_seconds"] == 3600
    briefing.init_db()
    empty = client.get("/api/v1/briefing")
    assert empty.status_code == 200
    assert empty.json()["delivery"] is None


def _run(awaitable: Coroutine[Any, Any, dict[str, Any]]) -> dict[str, Any]:
    return asyncio.run(awaitable)
