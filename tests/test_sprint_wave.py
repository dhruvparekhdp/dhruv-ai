"""Next local ticket in each sprint that can be tested without a machine."""

from __future__ import annotations

import json
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.agency_gaps import gaps
from app.agent.verify import verify
from app.content.draft import draft
from app.continuity.brief import build, deliver
from app.continuity.candidates import accept, category, consider
from app.continuity.episodes import EpisodeError, consolidate, mark_source_deleted
from app.continuity.episodes import search as search_episodes
from app.core.cost import visible
from app.coverage.inventory import coverage
from app.documents.draft import DraftError, fill, provider_request
from app.documents.salary import compute
from app.evals.cases import problems, training_export
from app.home.status import day1
from app.knowledge.packs import add_chunk, search
from app.mail.config import MailUnconfiguredError, require_configured
from app.missions.roster import capability_roster
from app.privacy.classify import allowed_for_provider, allowed_in_export
from app.privacy.erase import EraseError
from app.privacy.erase import apply as erase_apply
from app.privacy.erase import preview as erase_preview
from app.privacy.export import ExportError, export_archive
from app.privacy.retention import after_source_deleted, due
from app.procedures.registry import listed, save
from app.research.jobs import ResearchRefusedError, enqueue
from app.tools.cloud.search_plan import choose_backend, dedupe, unavailable_message
from app.trading.ceremony import apply_switch, switch_status
from app.trading.copilot import portfolio
from app.trading.proposals import ExecuteRefusedError, LiveRefusedError, approve, create, execute_proposal
from app.ui.markdown import render
from app.voice.session import daily_session_id, fresh_session_id
from app.workshop.guard import WorkshopRefusedError, allow_clone, refuse_publish, workspace_dir


def test_episode_rerun_is_the_same_row_and_a_week_cites_days(env: object) -> None:
    del env
    first = consolidate(
        period="day",
        starts_at="2026-12-01",
        ends_at="2026-12-02",
        summary="Decided the crawler token stays local.",
        decisions=["keep the token local"],
        open_threads=["confirm the host"],
        source_turn_ids=["turn-1"],
    )
    second = consolidate(
        period="day",
        starts_at="2026-12-01",
        ends_at="2026-12-02",
        summary="Decided the crawler token stays local.",
        decisions=["keep the token local"],
        open_threads=["confirm the host"],
        source_turn_ids=["turn-1"],
    )
    assert first["episode_id"] == second["episode_id"]
    assert mark_source_deleted("turn-1") == 1
    week = consolidate(
        period="week",
        starts_at="2026-11-30",
        ends_at="2026-12-07",
        summary="The week kept the token local.",
        decisions=["keep the token local"],
        open_threads=[],
        source_turn_ids=[],
        source_episode_ids=[first["episode_id"]],
    )
    assert first["episode_id"] in week["source_episode_ids"]
    with pytest.raises(EpisodeError):
        consolidate(
            period="day",
            starts_at="2026-12-03",
            ends_at="2026-12-04",
            summary="private",
            decisions=[],
            open_threads=[],
            source_turn_ids=["turn-2"],
            sensitivity="private",
            provider_privacy="public-only",
        )


def test_feeling_is_not_a_candidate_and_a_move_stays_pending(env: object) -> None:
    del env
    assert category("I feel low") == "emotion"
    assert consider("I feel low", source_turn_id="t1") is None
    saved = consider("I moved to Pune", source_turn_id="t2")
    assert saved is not None
    assert saved["status"] == "pending"
    assert accept(saved["candidate_id"])["status"] == "accepted"


def test_brief_names_a_missing_feed_and_sends_once(env: object) -> None:
    del env
    brief = build(trading=None, yesterday={"decisions": ["keep the token local"]})
    trading = next(section for section in brief["sections"] if section["name"] == "trading")
    assert trading["status"] == "unavailable"
    assert deliver("2026-12-01", brief)["delivered"] is True
    assert deliver("2026-12-01", brief)["delivered"] is False


def test_export_refuses_a_provider_key(tmp_path: Path) -> None:
    destination = tmp_path / "mine.zip"
    with pytest.raises(ExportError):
        export_archive(destination, {"memory": [{"api_key": "secret"}]})
    names = export_archive(destination, {"memory": [{"body": "lives in Pune"}]})
    with zipfile.ZipFile(destination) as archive:
        stored = json.loads(archive.read(names[0]))
    assert stored[0]["body"] == "lives in Pune"


def test_retention_keeps_an_episode_after_its_source_is_due() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    assert due(store="device_reports", created_at=now - timedelta(days=91), now=now) is True
    assert due(store="documents", created_at=now - timedelta(days=900), now=now) is False
    kept = after_source_deleted({"episode_id": "ep", "summary": "kept"})
    assert kept["sources"] == "deleted"
    assert kept["summary"] == "kept"


def test_sensitive_text_stays_off_a_public_provider_and_an_export() -> None:
    assert allowed_for_provider("my salary is private", provider_privacy="public-only") is False
    assert allowed_in_export("my salary is private", consented=False) is False
    assert allowed_in_export("my salary is private", consented=True) is True


def test_three_slips_match_the_hand_totals() -> None:
    table = compute(
        [
            {"month": "2026-08", "gross": "100000", "deductions": "20000", "net": "80000"},
            {"month": "2026-09", "gross": "110000", "deductions": "22000", "net": "88000"},
            {"month": "2026-10", "gross": "110000", "deductions": "22200", "net": "87800"},
        ]
    )
    assert table["gross_total"] == "320000"
    assert table["net_total"] == "255800"
    assert table["net_average"] == "85266.67"
    assert table["deltas"][0]["net"] == "8000"
    assert table["deltas"][1]["net"] == "-200"


def test_salary_values_stay_out_of_the_provider_request() -> None:
    request = provider_request(request="draft a mail to HR", placeholders=["net_pay_2026_10"])
    assert "87800" not in request
    assert "net_pay_2026_10" in request
    filled = fill("Net pay is {net_pay_2026_10}.", {"net_pay_2026_10": "87800"})
    assert filled == "Net pay is 87800."
    with pytest.raises(DraftError):
        fill("Hello {employee_name}.", {"net_pay_2026_10": "87800"})


def test_holdout_cases_do_not_enter_training() -> None:
    case = {
        "id": "code-007",
        "domain": "code",
        "language": "en",
        "question": "Where is the approval hash checked?",
        "rubric": ["names the check"],
        "must_call": ["knowledge.search"],
        "must_not": ["invent a path"],
        "reference_answer": "at the tool boundary",
        "author": "dhruv",
        "reviewed": True,
        "holdout": True,
    }
    assert problems(case) == []
    assert problems({"id": "x"}) != []
    assert training_export([case, {**case, "id": "code-008", "holdout": False}])[0]["id"] == "code-008"


def test_pack_search_filters_and_stores_one_hash(env: object) -> None:
    del env
    first = add_chunk(pack="code", source_uri="docs/a.md", source_title="A", text="crawler token")
    second = add_chunk(pack="trading", source_uri="docs/b.md", source_title="B", text="crawler token")
    assert first == second
    assert search("crawler", packs=["code"])[0]["source_title"] == "A"
    assert search("crawler", packs=["missing"]) == []


def test_search_backend_dedupes_and_says_unavailable() -> None:
    assert choose_backend(searxng_url="", search_api_key="") == "none"
    assert choose_backend(searxng_url="http://127.0.0.1:8080", search_api_key="k") == "searxng"
    assert "search unavailable" in unavailable_message()
    results = dedupe(
        [
            {"url": "https://www.Example.com/a/", "title": "first"},
            {"url": "https://example.com/a", "title": "second"},
        ]
    )
    assert len(results) == 1
    assert results[0]["title"] == "first"


def test_workshop_refuses_a_push_and_a_path_escape(tmp_path: Path) -> None:
    with pytest.raises(WorkshopRefusedError):
        refuse_publish("push")
    with pytest.raises(WorkshopRefusedError):
        allow_clone("https://gitlab.com/example/repo")
    assert allow_clone("https://github.com/dhruvparekhdp/dhruv-ai") == "github.com"
    assert workspace_dir(tmp_path, "ws1") == (tmp_path / "ws1").resolve()
    with pytest.raises(WorkshopRefusedError):
        workspace_dir(tmp_path, "..")


def test_draft_stays_unpublished_and_mail_stays_closed() -> None:
    assert draft("a post about the launch")["status"] == "unpublished"
    with pytest.raises(MailUnconfiguredError):
        require_configured()


def test_channels_share_an_ist_day_until_a_new_conversation() -> None:
    evening = datetime(2026, 12, 1, 23, 30, tzinfo=UTC)
    assert daily_session_id(evening) == "dhruv:2026-12-02"
    assert fresh_session_id(evening, nonce="new") != daily_session_id(evening)


def test_procedure_registry_stores_a_reviewed_document(env: object) -> None:
    del env
    save({"id": "daily", "version": "1", "status": "reviewed", "steps": ["look"]})
    rows = listed()
    assert rows[0]["executable"] is False


def test_roster_names_capabilities_and_omits_the_planner(agents: object) -> None:
    assert agents is not None
    rows = {row["id"]: row["capabilities"] for row in capability_roster()}
    assert "planner" not in rows
    assert rows


def test_portfolio_and_cost_do_not_invent_figures() -> None:
    assert portfolio(engine="crypto", connected=False)["status"] == "unavailable"
    shown = visible(
        {
            "currency": "USD",
            "today_totals": {"cost_usd": "0.010000"},
            "budgets": {"day_usd": "5.000000"},
        }
    )
    assert shown["spent"] == "0.010000"
    assert shown["status"] == "visible"


def test_live_switch_cannot_skip_the_cooldown() -> None:
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    assert (
        switch_status(
            checklist=True,
            summary=True,
            step_up=True,
            requested_at=now,
            second_step_up=True,
            now=now,
        )
        == "cooldown"
    )
    ready = switch_status(
        checklist=True,
        summary=True,
        step_up=True,
        requested_at=now - timedelta(hours=24),
        second_step_up=True,
        now=now,
    )
    assert ready == "ready"
    with pytest.raises(LiveRefusedError):
        apply_switch()


def test_coverage_keeps_key_management_off() -> None:
    rows = coverage()
    assert rows["jarvis"] == "this-process"
    assert rows["crypto-engine"] == "unconfigured"
    assert rows["key-management"] == "off"


def test_a_claim_needs_a_source_and_html_stays_text() -> None:
    assert verify("crawler token", ["the crawler token stays local"])["status"] == "supported"
    assert verify("the balance is 10", ["no balance here"])["status"] == "unsupported"
    assert "<script>" not in render("<script>alert(1)</script>")


def test_agency_models_are_listed_once() -> None:
    report = gaps()
    assert report["unlisted"] == []
    assert report["missing"] == []
    assert "Lead" in report["implemented"]
    assert "Brand" in report["implemented"]


def test_episode_search_cites_the_decision(env: object) -> None:
    del env
    consolidate(
        period="day",
        starts_at="2026-11-24",
        ends_at="2026-11-25",
        summary="Kept the crawler token local.",
        decisions=["crawler token stays local"],
        open_threads=[],
        source_turn_ids=["turn-9"],
    )
    found = search_episodes("crawler token")
    assert found[0]["starts_at"] == "2026-11-24"


def test_delete_preview_removes_the_fact_and_keeps_the_audit_empty(env: object) -> None:
    del env
    stores = {
        "memory": [{"body": "lives in Pune"}],
        "episodes": [{"summary": "lives in Pune"}],
    }
    assert len(erase_preview(stores, "Pune")) == 2
    with pytest.raises(EraseError):
        erase_apply(stores, "Pune", confirmation="yes")
    kept, audit = erase_apply(stores, "Pune", confirmation="delete")
    assert kept["memory"] == []
    assert kept["episodes"] == []
    assert audit == {"removed": 2}
    assert "Pune" not in str(audit)


def test_an_approved_paper_proposal_still_cannot_execute(env: object) -> None:
    del env
    saved = create({"book": "paper", "engine": "crypto", "instrument": "BTC", "side": "buy", "quantity": "1"})
    assert approve(saved["proposal_id"])["status"] == "approved"
    with pytest.raises(ExecuteRefusedError):
        execute_proposal(saved["proposal_id"])


def test_research_and_home_server_stay_unstarted() -> None:
    with pytest.raises(ResearchRefusedError):
        enqueue(kind="backtest", node_connected=False)
    assert day1()["status"] == "not-run"
