"""Local contracts for sprints 41 through 44. Engines and the Lenovo are not called."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.coverage.check import CoverageError, change_setting, counts, gaps, rotate_key
from app.market.watch import advisory, cooled, move_score, nse_open, price_signal, proposal_from_advisory
from app.research.catalog import CatalogError, plan
from app.research.jobs import ResearchRefusedError
from app.research.queue import apply_to_settings, cancel, combined, finish_current, normalise, start
from app.trading.honesty import distinguishable
from app.trading.review import ReviewError, review
from app.trading.strategy_change import confirm, propose
from app.trading.strategy_report import ReportError, guard, recommend

_CATALOG = [
    {
        "id": "crypto.backtest.basic",
        "command": ["python", "-m", "scripts.run_backtest"],
        "params": {"days": {"type": "int", "min": 1, "max": 30}},
    }
]


def _trades(count: int, pnl: str = "1", currency: str = "USD") -> list[dict[str, str]]:
    return [{"pnl": pnl, "currency": currency, "book": "paper"} for _ in range(count)]


def test_a_short_sample_has_no_recommendation_and_currencies_do_not_mix() -> None:
    assert review(_trades(3))["status"] == "insufficient"
    assert recommend(review(_trades(3)), significant=True) == []
    mixed = [*_trades(30), {"pnl": "1", "currency": "INR", "book": "paper"}]
    with pytest.raises(ReviewError):
        review(mixed)


def test_noise_is_not_a_finding_and_a_real_gap_is() -> None:
    flat = ["0"] * 30
    assert distinguishable(flat, "0") is False
    assert recommend({"status": "ok", "expectancy": "0.0000"}, significant=False) == []
    moved = ["10"] * 30
    assert distinguishable(moved, "0") is True
    advice = recommend({"status": "ok", "expectancy": "10.0000"}, significant=True)
    assert advice[0]["kind"] == "keep"
    guard("expectancy 10.0000", {"10.0000"})
    with pytest.raises(ReportError):
        guard("expectancy 99", {"10.0000"})


def test_confirming_a_strategy_change_does_not_apply_it() -> None:
    proposal = propose(engine="crypto", strategy="breakout", change="pause", evidence="expectancy")
    confirmed = confirm(proposal)
    assert confirmed["applied"] is False
    assert confirmed["engine_result"] == "unconfigured"


def test_nse_hours_and_a_missing_price_are_explicit() -> None:
    monday = datetime(2026, 11, 30, 4, 30, tzinfo=UTC)
    assert nse_open(monday) is True
    assert nse_open(monday.replace(hour=12)) is False
    assert nse_open(datetime(2026, 11, 29, 5, tzinfo=UTC)) is False
    assert price_signal(last=None, atr="1")["status"] == "unavailable"


def test_advisory_has_no_order_and_respects_cooldown() -> None:
    score = move_score(["price_atr_2_5x", "volume_spike_3x"])
    body = advisory(instrument="BTCUSDT", score=score, evidence=[{"type": "price", "id": "1"}])
    assert "quantity" not in body
    assert body["related"]["sector"] == "crypto"
    now = datetime(2026, 12, 1, 10, tzinfo=UTC)
    assert cooled(now - timedelta(hours=1), now, previous="0.70", current="0.72") is True
    assert cooled(now - timedelta(hours=1), now, previous="0.70", current="0.90") is False
    assert proposal_from_advisory(tapped=False)["status"] == "not_requested"
    assert proposal_from_advisory(tapped=True)["book"] == "paper"


def test_only_a_declared_job_can_be_planned_and_a_batch_stays_sequential() -> None:
    argv = plan(_CATALOG, "crypto.backtest.basic", {"days": "5"})
    assert argv[0] == "python"
    with pytest.raises(CatalogError):
        plan(_CATALOG, "crypto.backtest.basic", {"days": "400"})
    with pytest.raises(CatalogError):
        plan(_CATALOG, "crypto.unknown", {})
    rows = start(["a", "b", "c"])
    assert [row["status"] for row in rows] == ["running", "queued", "queued"]
    stepped = finish_current(rows)
    assert [row["status"] for row in stepped] == ["succeeded", "running", "queued"]
    stopped = cancel(stepped)
    assert [row["status"] for row in stopped] == ["succeeded", "cancelled", "skipped"]
    assert normalise([{"pnl": "1"}, {"pnl": "-1"}])["source"] == "jarvis"
    assert combined([{"id": "a", "status": "ok"}], variants=20)["overfitting_warning"] is True
    with pytest.raises(ResearchRefusedError):
        apply_to_settings()


def test_every_inventory_item_has_a_reasoned_disposition() -> None:
    assert gaps() == []
    summary = counts()
    assert summary["uncovered"] == 0
    assert summary["excluded"] >= 1
    with pytest.raises(CoverageError):
        change_setting("live_orders", secret=False)
    with pytest.raises(CoverageError):
        change_setting("api_token", secret=True)
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    with pytest.raises(CoverageError):
        rotate_key(enabled=False, requested_at=now, now=now, value="super-secret")
    ready = rotate_key(
        enabled=True,
        requested_at=now - timedelta(hours=24),
        now=now,
        value="super-secret",
    )
    assert ready["stored"] == "no"
    assert "super-secret" not in str(ready)
