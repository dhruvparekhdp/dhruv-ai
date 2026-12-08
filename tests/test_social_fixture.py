"""Sprint 53 social fixture scaffolding."""

from __future__ import annotations

import json

import pytest

import app.tools.cloud.social  # noqa: F401
from agency import migrate
from app.missions.models import ApprovalDecision
from app.missions import store as mission_store
from app.social.fixtures import adapter_for, reset_fixtures
from app.social import store as social_store
from app.tools.executor import execute_tool
from app.tools.registry import Capability


@pytest.fixture
def social_fixture(env: object, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("JARVIS_SOCIAL_FIXTURE", "1")
    mission_store.init_db()
    migrate.migrate_up()
    reset_fixtures()
    from agency import store as agency_store

    brand = agency_store.create_brand("Fixture Brand", "agency", slug="fixture-brand")
    account = social_store.create_account(
        brand.id,
        platform="instagram",
        handle="fixtureco",
        label="Main IG",
    )
    return str(account["account_id"])


async def _social(tool: str, arguments: dict, *, approval_id: str | None = None) -> str:
    return await execute_tool(
        tool,
        arguments,
        granted_capabilities={Capability.READ, Capability.WRITE},
        allowed_tools=["social.feed", "social.mentions", "social.publish"],
        mission_id="msn_soc",
        agent_id="marketing",
        approval_id=approval_id,
    )


@pytest.mark.asyncio
async def test_feed_and_mentions_from_fixture(social_fixture: str, env: object) -> None:
    del env
    from agency import store as agency_store

    brand = agency_store.list_brands(limit=1)[0]
    base = {"brand_id": brand.id, "account_id": social_fixture}
    feed = json.loads(await _social("social.feed", base))
    assert feed["posts"][0]["platform"] == "instagram"
    mentions = json.loads(await _social("social.mentions", base))
    assert mentions["mentions"][0]["author"] == "fan@example.com"


@pytest.mark.asyncio
async def test_publish_parks_without_approval(social_fixture: str, env: object) -> None:
    del env
    from agency import store as agency_store

    brand = agency_store.list_brands(limit=1)[0]
    args = {
        "brand_id": brand.id,
        "account_id": social_fixture,
        "body": "New creative",
        "content_hash": "abc123def456",
    }
    parked = await _social("social.publish", args)
    assert "approval" in parked.lower()


@pytest.mark.asyncio
async def test_publish_after_approval_records_fixture_post(social_fixture: str, env: object) -> None:
    del env
    from agency import store as agency_store

    brand = agency_store.list_brands(limit=1)[0]
    args = {
        "brand_id": brand.id,
        "account_id": social_fixture,
        "body": "Scheduled post",
        "content_hash": "deadbeefcafe",
    }
    approval_id = mission_store.create_approval(
        mission_id="msn_soc",
        task_id="task_soc",
        agent_id="marketing",
        tool_name="social.publish",
        tool_arguments=args,
        risk="dangerous",
    )
    assert mission_store.decide_approval(approval_id, ApprovalDecision.APPROVED, decided_by="test")
    result = json.loads(await _social("social.publish", args, approval_id=approval_id))
    assert result["status"] == "published"


@pytest.mark.asyncio
async def test_adapter_publish_without_approval_returns_honest_text(
    env: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del env
    monkeypatch.setenv("JARVIS_SOCIAL_FIXTURE", "1")
    reset_fixtures()
    adapter = adapter_for("x", "@fixture")
    result = await adapter.publish(body="hi", content_hash="hash123456", approved=False)
    assert result["status"] == "needs_approval"
    assert "approval" in result["message"].lower()


@pytest.mark.asyncio
async def test_social_account_crud_is_brand_scoped(env: object, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JARVIS_SOCIAL_FIXTURE", "1")
    migrate.migrate_up()
    from agency import store as agency_store

    brand_a = agency_store.create_brand("A", "agency", slug="brand-a")
    brand_b = agency_store.create_brand("B", "agency", slug="brand-b")
    acct = social_store.create_account(brand_a.id, platform="linkedin", handle="acme")
    assert social_store.get_account(brand_a.id, acct["account_id"]) is not None
    assert social_store.get_account(brand_b.id, acct["account_id"]) is None