"""S10 connected-project contracts, coverage gate, honesty, paper proposals, and review tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.contracts.trading_v1 import auth as trading_auth
from app.contracts.trading_v1 import models as trading_models
from app.contracts.trading_v1 import routes as trading_routes
from app.coverage import check as coverage_check
from app.coverage import inventory as coverage_inventory
from app.projects import registry as projects_registry
from app.trading import ceremony, copilot, honesty, proposals, review, review_math, risk, signals, strategy_report


def _sample_trades(
    count: int,
    *,
    currency: str = "INR",
    book: str = "paper",
    pnl: str = "10.00",
) -> list[dict[str, str]]:
    return [{"currency": currency, "book": book, "pnl": pnl} for _ in range(count)]


# ---------------------------------------------------------------------------
# 1. Inventory coverage gate
# ---------------------------------------------------------------------------


def test_inventory_coverage_gate_has_no_gaps() -> None:
    assert coverage_check.gaps() == []
    counts = coverage_check.counts()
    assert counts["uncovered"] == 0
    assert sum(counts[k] for k in ("read", "control", "job", "ui_link", "excluded")) > 0


def test_unclassified_or_unreasoned_capability_fails_coverage_gate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_inventory: dict[str, list[dict[str, str]]] = {
        "crypto": [
            {"id": "crypto.ok", "kind": "route"},
            {"id": "crypto.missing", "kind": "route"},
            {"id": "crypto.bad_disp", "kind": "setting"},
            {"id": "crypto.excluded_no_reason", "kind": "secret"},
        ]
    }
    fake_coverage: dict[str, Any] = {
        "items": {
            "crypto.ok": {"disposition": "read"},
            "crypto.bad_disp": {"disposition": "unknown_value"},
            "crypto.excluded_no_reason": {"disposition": "excluded", "reason": "   "},
        }
    }

    def fake_load(name: str) -> dict[str, Any]:
        return fake_inventory if name == "engine-inventory.yaml" else fake_coverage

    monkeypatch.setattr(coverage_check, "_load", fake_load)

    missing = coverage_check.gaps()
    assert missing == ["crypto.missing", "crypto.bad_disp", "crypto.excluded_no_reason"]


def test_coverage_inventory_and_projects_report_unconfigured_honestly() -> None:
    cov = coverage_inventory.coverage()
    assert cov["jarvis"] == "this-process"
    assert cov["crypto-engine"] == "unconfigured"
    assert cov["nse-engine"] == "unconfigured"
    assert cov["docai"] == "unconfigured"
    assert cov["key-management"] == "off"

    statuses = {row["project"]: row["status"] for row in projects_registry.status()}
    assert statuses == {
        "jarvis": "this-process",
        "crypto-engine": "unconfigured",
        "nse-engine": "unconfigured",
        "docai": "unconfigured",
    }


def test_settings_and_key_rotation_boundaries() -> None:
    assert coverage_check.change_setting("refresh_interval", secret=False) == "proposed"
    with pytest.raises(coverage_check.CoverageError):
        coverage_check.change_setting("mode", secret=False)
    with pytest.raises(coverage_check.CoverageError):
        coverage_check.change_setting("live_orders", secret=False)
    with pytest.raises(coverage_check.CoverageError):
        coverage_check.change_setting("api_key", secret=True)

    now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    with pytest.raises(coverage_check.CoverageError):
        coverage_check.rotate_key(enabled=False, requested_at=now - timedelta(hours=48), now=now, value="secret")
    with pytest.raises(coverage_check.CoverageError):
        coverage_check.rotate_key(enabled=True, requested_at=now - timedelta(hours=1), now=now, value="secret")


# ---------------------------------------------------------------------------
# 2. Disconnected / stale trading engine honesty & read-only contract
# ---------------------------------------------------------------------------


def test_disconnected_engine_reports_unavailable_without_fabricating_balances() -> None:
    disconnected = copilot.portfolio(engine="crypto-engine", connected=False, balances={"USDT": "999"})
    assert disconnected == {"engine": "crypto-engine", "status": "unavailable", "balances": None}

    missing_balances = copilot.portfolio(engine="nse-engine", connected=True, balances=None)
    assert missing_balances == {"engine": "nse-engine", "status": "unavailable", "balances": None}

    connected = copilot.portfolio(engine="crypto-engine", connected=True, balances={"USDT": "100.00"})
    assert connected == {"engine": "crypto-engine", "status": "ok", "balances": {"USDT": "100.00"}}


def test_missing_or_zero_price_reports_unavailable() -> None:
    assert signals.move(last=None, previous="100.00")["status"] == "unavailable"
    assert signals.move(last="100.00", previous=None)["status"] == "unavailable"
    assert signals.move(last="100.00", previous="0")["status"] == "unavailable"

    alert = signals.move(last="105.00", previous="100.00", threshold="0.03")
    assert alert["status"] == "alert"
    assert alert["change"] == "0.0500"


def test_trading_v1_contract_is_read_only_and_fails_closed() -> None:
    assert "live" not in {mode.value for mode in trading_models.Mode}

    for path in trading_routes.PATHS:
        assert trading_routes.decide("GET", path).status_code == 200
        for method in trading_routes.MUTATING_METHODS:
            assert trading_routes.decide(method, path).status_code == 405

    assert trading_routes.decide("GET", "/integration/v1/unknown").status_code == 404
    assert trading_auth.bearer_matches("any-token", "") is False
    assert trading_auth.bearer_matches("any-token", None) is False
    assert trading_auth.bearer_matches("secret", "secret") is True

    stale_live = risk.verdict(
        [risk.size_check(notional="100", cap="1000")],
        book="live",
        price_stale=True,
        kill_switch=False,
        leveraged=False,
        has_stop=True,
    )
    assert stale_live["verdict"] == "block"


# ---------------------------------------------------------------------------
# 3. Paper proposals allowed; live proposals and live execution refused
# ---------------------------------------------------------------------------


def test_paper_proposal_create_and_approve_while_live_and_execute_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "s10_proposals.db"
    monkeypatch.setenv("JARVIS_DB_PATH", str(db_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert proposals.live_trading_open() is False

    created = proposals.create(
        {
            "engine": "nse",
            "book": "paper",
            "instrument": "NSE:INFY",
            "side": "buy",
            "quantity": "10",
        }
    )
    assert created["status"] == "proposed"
    assert created["proposal_id"].startswith("prop_")

    approved = proposals.approve(created["proposal_id"])
    assert approved == {"proposal_id": created["proposal_id"], "status": "approved"}

    with pytest.raises(proposals.LiveRefusedError):
        proposals.create(
            {
                "engine": "nse",
                "book": "live",
                "instrument": "NSE:INFY",
                "side": "buy",
                "quantity": "10",
            }
        )

    with pytest.raises(proposals.ExecuteRefusedError):
        proposals.execute_proposal(created["proposal_id"])

    now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    assert (
        ceremony.switch_status(
            checklist=True,
            summary=True,
            step_up=True,
            requested_at=now - timedelta(hours=25),
            second_step_up=True,
            now=now,
        )
        == "ready"
    )
    with pytest.raises(proposals.LiveRefusedError):
        ceremony.apply_switch()


# ---------------------------------------------------------------------------
# 4. Strategy review refuses short samples (< 30) and mixed currencies
# ---------------------------------------------------------------------------


def test_strategy_review_refuses_short_samples_and_mixed_currencies() -> None:
    short = review.review(_sample_trades(29, currency="INR", book="paper"))
    assert short == {"status": "insufficient", "trades": "29", "recommendations": []}
    assert review_math.win_rate(wins=15, trades=29)["status"] == "insufficient"
    assert honesty.distinguishable(["1.0"] * 29, "5.0") is False
    assert strategy_report.recommend(short, significant=True) == []

    mixed_currency = _sample_trades(20, currency="INR", book="paper") + _sample_trades(
        10, currency="USDT", book="paper"
    )
    with pytest.raises(review.ReviewError):
        review.review(mixed_currency)

    mixed_book = _sample_trades(20, currency="INR", book="paper") + _sample_trades(
        10, currency="INR", book="shadow"
    )
    with pytest.raises(review.ReviewError):
        review.review(mixed_book)

    valid_trades = _sample_trades(20, currency="INR", book="paper", pnl="15.00") + _sample_trades(
        10, currency="INR", book="paper", pnl="-5.00"
    )
    ok = review.review(valid_trades)
    assert ok["status"] == "ok"
    assert ok["currency"] == "INR"
    assert ok["book"] == "paper"
    assert ok["trades"] == "30"
    assert ok["expectancy"] == "8.3333"
    assert ok["profit_factor"] == "6.0000"
    assert ok["max_drawdown"] == "50.00"

    with pytest.raises(strategy_report.ReportError):
        strategy_report.guard("Expectancy is 99.99 across 30 trades.", {"8.3333", "30"})
