"""Vault document store and vault.search tool."""

from __future__ import annotations

import json

import pytest

import app.tools.cloud.vault  # noqa: F401
from app.tools.executor import execute_tool
from app.tools.registry import Capability
from app.vault import store


@pytest.fixture
def vault_db(agents: object) -> None:
    del agents
    store.init_db()


def test_upsert_by_path_and_search(vault_db: None) -> None:
    first = store.upsert_document(
        "notes/travel.md",
        title="Travel",
        body_text="Monsoon trips to the Western Ghats",
    )
    second = store.upsert_document(
        "notes/travel.md",
        title="Travel updated",
        body_text="Monsoon trips to the Western Ghats and Goa",
    )
    assert first["doc_id"] == second["doc_id"]
    assert second["title"] == "Travel updated"
    assert len(second["sha256"]) == 64

    hits = store.search("western ghats")
    assert len(hits) == 1
    assert hits[0]["path"] == "notes/travel.md"

    assert store.search("missing topic") == []


@pytest.mark.asyncio
async def test_vault_search_tool(vault_db: None) -> None:
    store.upsert_document("ideas/jarvis.md", title="Jarvis", body_text="personal assistant vault")
    raw = await execute_tool(
        "vault.search",
        {"query": "vault"},
        granted_capabilities={Capability.READ},
        allowed_tools=["vault.search"],
        mission_id="msn_vault",
        agent_id="assistant",
    )
    payload = json.loads(raw)
    assert payload[0]["path"] == "ideas/jarvis.md"