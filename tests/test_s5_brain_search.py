"""Sprint S5: local-first brain routing and self-hosted SearXNG web search."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agent.engines import EngineRouter
from app.brain import direct, routing
from app.core.db import fetch_one, get_conn
from app.memory import store as memory_store
from app.search.service import SearchError, fetch_page, query_is_sensitive, search_query
from app.tools.cloud import search_plan


def _run(awaitable: Coroutine[Any, Any, str]) -> str:
    return asyncio.run(awaitable)


def _mission_count() -> int:
    with get_conn() as conn:
        row = fetch_one(conn, "SELECT COUNT(*) AS n FROM missions")
    assert row is not None
    return int(row["n"])


def test_routing_table_limits_external_escalations() -> None:
    assert routing.max_external_calls("local") == 0
    assert routing.max_external_calls("research") == 1
    assert routing.max_external_calls("fast") is None
    assert routing.escalation_count("OLLAMA") == 0
    assert routing.escalation_count("DIRECT") == 0
    assert routing.escalation_count("GROQ") == 1
    assert routing.escalation_count("GEMINI") == 1
    assert routing.route_name(provider="DIRECT", mode="fast", deterministic=True) == "deterministic"
    assert routing.route_name(provider="OLLAMA", mode="local", deterministic=False) == "local"
    assert routing.route_name(provider="ECHO", mode="local", deterministic=False) == "echo"
    assert routing.route_name(provider="GROQ", mode="research", deterministic=False) == "external"


def test_arithmetic_and_user_project_memory_skip_providers_and_missions(
    client: TestClient, session_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_provider(self: EngineRouter, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("provider must not be called for local-first direct answers")

    monkeypatch.setattr(EngineRouter, "chat", fail_provider)
    before_missions = _mission_count()

    for prompt, expected in [
        ("what is 15 * 6?", "90"),
        ("25 + 17", "42"),
        ("calculate (100 - 40) / 3", "20"),
    ]:
        res = client.post(
            "/api/v1/command",
            json={"session_id": session_id, "prompt": prompt},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["provider"] == "DIRECT"
        assert body["route"] == "deterministic"
        assert body["escalations"] == 0
        assert body["stop_reason"] == "deterministic_calculation"
        assert body["response"] == expected

    memory_store.init_db()
    memory_store.write("user", "city", "Pune", source="user", source_ref="s5-test")
    memory_store.write("project", "stack", "FastAPI + SQLite", source="user", source_ref="s5-test")
    memory_store.write(
        "user",
        "secret pin",
        "9999",
        source="user",
        source_ref="s5-test",
        sensitivity="private",
    )

    for prompt, expected_value in [
        ("what is my city?", "Pune"),
        ("what is the project stack?", "FastAPI + SQLite"),
        ("what is my stack?", "FastAPI + SQLite"),
    ]:
        res = client.post(
            "/api/v1/command",
            json={"session_id": session_id, "prompt": prompt},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["provider"] == "DIRECT"
        assert body["route"] == "deterministic"
        assert body["escalations"] == 0
        assert body["stop_reason"] == "stored_memory"
        assert expected_value in body["response"]

    assert direct.direct_answer("what is my secret pin?") is None
    assert _mission_count() == before_missions


def test_search_plan_backend_selection_and_dedupe() -> None:
    assert search_plan.choose_backend(searxng_url="http://127.0.0.1:8888", search_api_key="k") == "searxng"
    assert search_plan.choose_backend(searxng_url="", search_api_key="k") == "tavily"
    assert search_plan.choose_backend(searxng_url="", search_api_key="") == "none"
    assert "SEARXNG_URL" in search_plan.unavailable_message()

    deduped = search_plan.dedupe([
        {"url": "https://www.Example.com/docs/", "title": "First"},
        {"url": "https://example.com/docs", "title": "Duplicate"},
        {"url": "https://example.com/other", "title": "Other"},
    ])
    assert [item["title"] for item in deduped] == ["First", "Other"]


def test_local_fixture_searxng_broker_returns_attributed_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SEARXNG_URL", "http://127.0.0.1:8888")
    monkeypatch.delenv("SEARCH_API_KEY", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "127.0.0.1"
        assert request.url.path == "/search"
        assert request.url.params.get("format") == "json"
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "title": "FastAPI Docs",
                        "url": "https://fastapi.tiangolo.com/",
                        "content": "FastAPI framework, high performance.",
                    },
                    {
                        "title": "SQLite Docs",
                        "url": "https://www.sqlite.org/docs.html",
                        "content": "SQLite documentation.",
                    },
                ]
            },
        )

    text = _run(search_query("fastapi sqlite", transport=httpx.MockTransport(handler)))
    assert "provider: searxng" in text
    assert "status: ok" in text
    assert "https://fastapi.tiangolo.com/" in text
    assert "https://www.sqlite.org/docs.html" in text
    assert "fetched: false" in text
    assert "pages_were_not_fetched: true" in text
    assert "untrusted evidence" in text


def test_missing_or_failing_broker_returns_honest_unavailable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    monkeypatch.delenv("SEARCH_API_KEY", raising=False)

    def must_not_call(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"unexpected network call to {request.url}")

    unavailable = _run(search_query("python 3.12 release", transport=httpx.MockTransport(must_not_call)))
    assert "provider: none" in unavailable
    assert "status: unavailable" in unavailable
    assert "The query was not sent." in unavailable
    assert "https://" not in unavailable

    monkeypatch.setenv("SEARXNG_URL", "http://127.0.0.1:8888")

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    failed = _run(search_query("python 3.12 release", transport=httpx.MockTransport(timeout_handler)))
    assert "provider: searxng" in failed
    assert "status: failed" in failed
    assert "https://" not in failed


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://127.0.0.1/admin",
        "http://[::1]/admin",
        "http://localhost/secret",
        "http://10.0.0.1/internal",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://service.internal/health",
        "file:///etc/passwd",
        "https://user:pass@example.com/",
    ],
)
def test_adversarial_private_loopback_and_metadata_urls_are_refused(bad_url: str) -> None:
    def must_not_fetch(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"should never fetch {request.url}")

    def public_resolver(_host: str) -> list[str]:
        return ["93.184.216.34"]

    with pytest.raises(SearchError):
        _run(
            fetch_page(
                bad_url,
                transport=httpx.MockTransport(must_not_fetch),
                resolver=public_resolver,
            )
        )


def test_redirect_to_metadata_ip_is_refused() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(
            302,
            headers={"location": "http://169.254.169.254/latest/meta-data/"},
        )

    def public_resolver(_host: str) -> list[str]:
        return ["93.184.216.34"]

    with pytest.raises(SearchError, match="public address"):
        _run(
            fetch_page(
                "https://example.com/redirect",
                transport=httpx.MockTransport(handler),
                resolver=public_resolver,
            )
        )
    assert all("169.254.169.254" not in url for url in seen)


@pytest.mark.parametrize(
    "secret_query",
    [
        "api_key=TEST_FIXTURE_NOT_A_REAL_KEY",
        "my password for gmail",
        "check my aadhaar card status",
        "paste my private key here",
    ],
)
def test_secret_shaped_queries_are_refused_without_sending(secret_query: str) -> None:
    assert query_is_sensitive(secret_query) is True

    def must_not_call(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"secret query sent to {request.url}")

    with pytest.raises(SearchError, match="not sent"):
        _run(search_query(secret_query, transport=httpx.MockTransport(must_not_call)))
