"""Sprint 54 agency read tools."""

from __future__ import annotations

import json

import pytest

import app.tools.cloud.agency  # noqa: F401
from agency import migrate, store as agency_store
from app.agents.registry import registry as agent_registry
from app.tools.executor import execute_tool
from app.tools.registry import Capability


@pytest.fixture
def agency_db(env: object) -> tuple[object, object]:
    del env
    migrate.migrate_up()
    owner = agency_store.create_brand("Studio", "agency", slug="studio")
    client = agency_store.create_client(owner.id, "Acme Co")
    return owner, client


async def _agency(tool: str, arguments: dict) -> str:
    return await execute_tool(
        tool,
        arguments,
        granted_capabilities={Capability.READ},
        allowed_tools=["agency.overview", "agency.clients"],
        mission_id="msn_agy",
        agent_id="marketing",
    )


@pytest.mark.asyncio
async def test_overview_and_clients_smoke(agency_db: tuple[object, object]) -> None:
    owner, client = agency_db
    overview = json.loads(await _agency("agency.overview", {"brand_id": owner.id}))
    assert overview["brand"]["name"] == "Studio"
    assert overview["client_count"] == 1
    listed = json.loads(await _agency("agency.clients", {"brand_id": owner.id}))
    assert listed["clients"][0]["id"] == client.id


@pytest.mark.asyncio
async def test_unknown_brand_refused(agency_db: tuple[object, object]) -> None:
    del agency_db
    out = await _agency("agency.overview", {"brand_id": "not_a_real_brand"})
    assert out.startswith("[error:")


def test_marketing_agent_has_no_send_or_publish(agents: object) -> None:
    del agents
    definition = agent_registry.get("marketing")
    assert definition is not None
    names = set(definition.tools)
    assert "mail.send" not in names
    assert "social.publish" not in names
    assert "agency.overview" in names