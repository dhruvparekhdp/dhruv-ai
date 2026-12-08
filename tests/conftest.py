"""Shared test fixtures.

Every test runs with no provider keys set, so the suite exercises the real code
path end to end (including the echo engine) without touching the network or
costing a token.

By default the backing store is a throwaway SQLite file. Set
JARVIS_TEST_DATABASE_URL to a Postgres connection string to run the identical
suite against Postgres instead:

    JARVIS_TEST_DATABASE_URL=postgresql://... pytest -q

That matters because production is meant to run on Postgres (Neon) while local
development runs on SQLite — the dual-dialect storage layer is only trustworthy
if both are actually tested.
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

TEST_PASSCODE = "test-passcode"

TEST_DATABASE_URL = os.getenv("JARVIS_TEST_DATABASE_URL", "").strip()

# Dropped and recreated between tests so each one starts empty.
_TABLES = (
    "tool_executions", "mood_checkins", "agent_trajectories", "sessions",
    "agent_messages", "approvals", "tasks", "missions", "memory_audit", "llm_calls",
    "memory_candidates", "episodes", "procedures", "memory_entries",
    "nodes", "node_enrolments", "todos", "todo_tracks",
    "device_reports", "skill_requests", "channel_state", "auth_settings",
    "watcher_checks", "watchers", "schedule_jobs",
    # Agency tables. CASCADE makes order irrelevant on Postgres; children are
    # listed first anyway so a future drop without CASCADE still works.
    "agy_template_fields", "agy_channel_templates",
    "agy_access_items", "agy_brand_profiles",
    "agy_estimate_lines", "agy_estimates", "agy_service_templates",
    "agy_research_notes", "agy_competitors", "agy_metric_entries",
    "agy_kpi_definitions", "agy_approvals", "agy_approvers", "agy_calendar_slots",
    "agy_content_revisions", "agy_content_items", "agy_content_ideas",
    "agy_templates", "agy_channels", "agy_campaigns", "agy_deliverables",
    "agy_tasks", "agy_projects", "agy_lead_stage_history", "agy_leads",
    "agy_contacts", "agy_clients", "agy_brands", "agy_schema_migrations",
    "work_tasks",
    "alerts",
    "permission_policy_versions",
    "permission_policy",
    "trade_proposals",
    "episodes",
    "memory_candidates",
    "brief_deliveries",
    "briefing_deliveries",
    "knowledge_chunks",
    "media_assets",
    "procedures",
    "project_workspaces",
    "project_workspace_grants",
    "project_workspace_events",
    "standing_grants",
    "agency_autonomy_halt",
    "social_accounts",
    "vault_documents",
)


def _reset_postgres() -> None:
    from app.core.db import execute, get_conn

    with get_conn() as conn:
        for table in _TABLES:
            execute(conn, f"DROP TABLE IF EXISTS {table} CASCADE")


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Isolated settings + database for one test."""
    monkeypatch.setenv("JARVIS_PASSCODE", TEST_PASSCODE)
    monkeypatch.setenv("JARVIS_DEEP_MODEL", "gemini:gemini-test-deep")
    monkeypatch.delenv("JARVIS_LOCAL_RESET", raising=False)
    monkeypatch.delenv("JARVIS_PERSONA_FILE", raising=False)
    monkeypatch.delenv("JARVIS_HEALTH_SIGNALS", raising=False)
    monkeypatch.delenv("SEARXNG_URL", raising=False)
    monkeypatch.delenv("JARVIS_MAIL_URL", raising=False)
    monkeypatch.setenv("JARVIS_HOST", "127.0.0.1")
    monkeypatch.delenv("JARVIS_DEV_INSECURE", raising=False)
    monkeypatch.delenv("JARVIS_ALLOW_PUBLIC_BIND", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    # A developer's real bot token must never reach a test: the app would start
    # long-polling it and answer the owner's real chat.
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setenv("JARVIS_SCHEDULE", "0")
    monkeypatch.setenv("JARVIS_TELEGRAM_POLL", "0")
    monkeypatch.delenv("JARVIS_DEBUG", raising=False)
    monkeypatch.delenv("JARVIS_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("JARVIS_MAX_BODY_BYTES", raising=False)
    monkeypatch.delenv("JARVIS_MISSION_RATE_LIMIT", raising=False)
    monkeypatch.delenv("JARVIS_LLM_RATE_LIMIT", raising=False)
    monkeypatch.delenv("JARVIS_APPROVAL_TTL_SECONDS", raising=False)
    monkeypatch.setenv("JARVIS_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    monkeypatch.setenv("JARVIS_LOCAL_REPOS", str(tmp_path / "local-repos"))
    monkeypatch.setenv("JARVIS_SANDBOX_RUNTIME", "none")
    monkeypatch.delenv("JARVIS_GITHUB_READ_TOKEN", raising=False)
    monkeypatch.delenv("JARVIS_SANDBOX_IMAGE", raising=False)

    if TEST_DATABASE_URL:
        monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    else:
        monkeypatch.setenv("JARVIS_DB_PATH", str(tmp_path / "test.db"))
        monkeypatch.delenv("DATABASE_URL", raising=False)

    from app.core.config import get_settings
    from app.core.http_guard import reset_rate_limits
    from app.core.security import reset_auth_state

    get_settings.cache_clear()
    reset_auth_state()
    reset_rate_limits()
    if TEST_DATABASE_URL:
        _reset_postgres()

    yield
    get_settings.cache_clear()
    reset_auth_state()
    reset_rate_limits()


class ScriptedEngine:
    """Test double that returns a fixed sequence of engine results.

    The echo engine deliberately never emits tool calls, so it cannot exercise
    the agent loop. This lets tests drive tool calling, permission denial, and
    approval parking deterministically with no key and no network.
    """

    provider = "SCRIPTED"
    model = "scripted-test"

    def __init__(self, script: list[Any]) -> None:
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    def chat(self, messages, tools=None, max_tokens=1200):
        self.calls.append({"messages": list(messages), "tools": tools})
        if not self.script:
            from app.agent.engines import EngineResult

            return EngineResult(text="done", provider=self.provider, model=self.model)
        return self.script.pop(0)

    def complete(self, system_prompt: str, user_prompt: str):
        return self.chat(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]
        )


def scripted_router(script: list[Any]):
    """An EngineRouter whose whole chain is one ScriptedEngine."""
    from app.agent.engines import EngineRouter

    router = EngineRouter()
    engine = ScriptedEngine(script)
    router.groq = None
    router.gemini = None
    router.ollama = None
    router.echo = engine
    return router, engine


def text_result(text: str, **kwargs: Any):
    from app.agent.engines import EngineResult

    return EngineResult(
        text=text, provider="SCRIPTED", model="scripted-test",
        prompt_tokens=kwargs.pop("prompt_tokens", 10),
        completion_tokens=kwargs.pop("completion_tokens", 5), **kwargs,
    )


def tool_result(name: str, arguments: dict[str, Any], call_id: str = "call_1"):
    from app.agent.engines import EngineResult, ToolCall

    return EngineResult(
        text="", provider="SCRIPTED", model="scripted-test",
        prompt_tokens=10, completion_tokens=5,
        tool_calls=[ToolCall(id=call_id, name=name, arguments=arguments)],
    )


def auto_approver(mission_id: str, task_id: str, agent_id: str):
    """Create exact-call approvals scoped to the mission under test."""
    async def approve(tool_name: str, arguments: dict[str, Any]) -> str:
        from app.missions.models import ApprovalDecision
        from app.missions.store import create_approval, decide_approval
        from app.tools.registry import registry

        tool = registry.get(tool_name)
        assert tool is not None
        approval_id = create_approval(
            mission_id=mission_id,
            task_id=task_id,
            agent_id=agent_id,
            tool_name=tool_name,
            tool_arguments=arguments,
            risk=tool.policy.value,
        )
        assert decide_approval(approval_id, ApprovalDecision.APPROVED, decided_by="test")
        return approval_id
    return approve


@pytest.fixture
def agents(env: None):
    """Loaded agent + tool registries against the temp database."""
    import app.tools.cloud
    import app.tools.node  # noqa: F401 - registers tools
    from app.agents.registry import registry as agent_registry
    from app.core.telemetry import telemetry as telemetry_engine
    from app.memory import store as memory_store
    from app.missions import store

    telemetry_engine.init_db()
    store.init_db()
    memory_store.init_db()
    agent_registry.load()
    return agent_registry


@pytest.fixture
def telemetry(env: None):
    """A TelemetryEngine backed by the temp database."""
    from app.core.telemetry import telemetry as engine

    engine.init_db()
    return engine


@pytest.fixture
def client(env: None):
    """TestClient with the passcode header pre-attached.

    The orchestrator binds an EngineRouter at import time, so the module is
    reloaded here to pick up this test's environment.
    """
    from fastapi.testclient import TestClient

    import app.agent.orchestrator as orchestrator_module
    import app.main as main_module

    importlib.reload(orchestrator_module)
    importlib.reload(main_module)

    with TestClient(main_module.app) as test_client:
        test_client.headers.update({"X-Jarvis-Passcode": TEST_PASSCODE})
        yield test_client


@pytest.fixture
def session_id(client) -> str:
    response = client.post("/api/v1/session/start", json={})
    assert response.status_code == 201
    return response.json()["session_id"]
