"""knowledge.lookup: fixed hosts, honest misses, roles explained (D-042)."""

from __future__ import annotations

from typing import Any

import pytest

from app.tools.cloud import knowledge
from app.tools.registry import ToolError

PAGES = {
    "Narendra Modi": {
        "title": "Narendra Modi", "description": "Prime Minister of India since 2014",
        "extract": "Narendra Modi is an Indian politician.", "wikibase_item": "Q1058",
        "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Narendra_Modi"}},
    },
    "Prime Minister of India": {
        "title": "Prime Minister of India", "extract": "The head of government of India.",
        "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/PM"}},
    },
    "Jubilee (TV series)": {"title": "Jubilee (TV series)", "extract": "A drama series."},
}
ROLES = [("Member of the Lok Sabha", "2024-01-01"), ("Prime Minister of India", "2014-05-26")]


def _fake(calls: list[str], *, roles_fail: bool = False) -> Any:
    async def get_json(url: str, params: dict[str, str] | None = None) -> Any:
        calls.append(url)
        params = params or {}
        if url.startswith(knowledge.WIKIPEDIA_SUMMARY):
            title = url[len(knowledge.WIKIPEDIA_SUMMARY):].replace("_", " ")
            return PAGES.get(title)
        if url == knowledge.WIKIDATA_SPARQL:
            if roles_fail:
                raise ToolError("Wikipedia/Wikidata returned HTTP 429")
            return {"results": {"bindings": [
                {"roleLabel": {"value": label}, "start": {"value": start + "T00:00:00Z"}}
                for label, start in ROLES
            ]}}
        if "titles" in params:
            asked = params["titles"].split("|")
            return {"query": {"pages": {
                str(i): ({"title": t} if t in PAGES else {"title": t, "missing": ""})
                for i, t in enumerate(asked)
            }}}
        return {"query": {"search": [{"title": "Jubilee (TV series)"}]}}
    return get_json


async def test_person_is_explained_with_the_role_wikipedia_leads_with(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(knowledge, "_get_json", _fake(calls))

    out = await knowledge.knowledge_lookup_tool(topic="Narendra Modi India")

    assert out.startswith("Narendra Modi -- Prime Minister of India since 2014")
    assert "Current roles (Wikidata): Prime Minister of India (since 2014-05-26)" in out
    assert "About the role 'Prime Minister of India': The head of government" in out
    assert "https://en.wikipedia.org/wiki/Narendra_Modi" in out


async def test_private_person_gets_no_lookalike_article(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(knowledge, "_get_json", _fake([]))

    out = await knowledge.knowledge_lookup_tool(topic="Dhruv Atul Parekh Mumbai")

    assert "no article" in out
    assert "research mission" in out
    assert "A drama series" not in out


async def test_role_outage_still_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(knowledge, "_get_json", _fake([], roles_fail=True))

    out = await knowledge.knowledge_lookup_tool(topic="Narendra Modi")

    assert "Narendra Modi is an Indian politician." in out
    assert "Current roles unavailable" in out


async def test_only_the_pinned_hosts_are_contacted(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(knowledge, "_get_json", _fake(calls))

    await knowledge.knowledge_lookup_tool(topic="Narendra Modi https://evil.example/x")

    pinned = (knowledge.WIKIPEDIA_API, knowledge.WIKIPEDIA_SUMMARY, knowledge.WIKIDATA_SPARQL)
    assert calls
    assert all(url.startswith(pinned) for url in calls)


def test_lookup_runs_in_chat_without_approval(agents: Any) -> None:
    from app.tools.registry import check_permission
    from app.tools.registry import registry as tools

    assistant = agents.get("assistant")
    tool = tools.get("knowledge.lookup")
    assert tool is not None
    verdict = check_permission(
        tool, granted_capabilities=assistant.capabilities, allowed_tools=assistant.tools
    )
    assert verdict.allowed
    assert not verdict.needs_approval
    # The open web stays behind approval.
    web = tools.get("web.fetch")
    assert web is not None
    assert web.policy.requires_approval
