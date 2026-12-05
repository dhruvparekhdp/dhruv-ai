"""UI provider keys reach missions, public web reads skip approval, echo does not complete a tool mission."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.agent.engines import EngineRouter
from app.agents.runner import AgentRunner
from app.missions.models import MissionStatus, Task, TaskStatus, new_task_id
from app.missions.scheduler import MissionScheduler
from app.tools.cloud.escalation import CHAT_ONLY_TOOLS
from app.tools.registry import Capability, check_permission
from app.tools.registry import registry as tool_registry
from tests.conftest import scripted_router, text_result, tool_result


def test_stored_provider_key_is_used_when_settings_are_empty(
    env: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    del env
    monkeypatch.setenv("JARVIS_SECRETS_KEY_PATH", str(tmp_path / "provider.key"))
    from app.core import provider_secrets
    from app.core.config import get_settings

    get_settings.cache_clear()
    provider_secrets.init_db()
    provider_secrets.save("groq", "gsk_test_key_value_1234")
    router = EngineRouter()
    assert router.groq is not None
    assert router.settings.groq_api_key == "gsk_test_key_value_1234"


def test_router_boots_when_the_provider_store_is_not_ready(
    env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    del env

    def boom(provider: str) -> str:
        raise RuntimeError(f"{provider} database is not ready")

    monkeypatch.setattr("app.core.provider_secrets.current_key", boom)
    router = EngineRouter()
    assert router.groq is None
    assert router.gemini is None


def test_scheduler_follows_the_reloaded_router(
    env: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    del env
    monkeypatch.setenv("JARVIS_SECRETS_KEY_PATH", str(tmp_path / "provider.key"))
    from app.agent.orchestrator import orchestrator
    from app.core import provider_secrets
    from app.core.config import get_settings
    from app.missions.scheduler import scheduler

    get_settings.cache_clear()
    provider_secrets.init_db()
    provider_secrets.save("gemini", "AIza-test-key-value")
    previous = orchestrator.engines
    try:
        orchestrator.reload_provider_engines()
        live = scheduler.runner._router()
        assert live is orchestrator.engines
        assert live.gemini is not None
        assert live.settings.gemini_api_key == "AIza-test-key-value"
    finally:
        orchestrator.engines = previous


async def test_public_web_fetch_runs_in_chat_without_approval(agents: Any) -> None:
    assistant = agents.get("assistant")
    assert assistant is not None
    definition = replace(assistant, id="chat", tools=[*assistant.tools, *CHAT_ONLY_TOOLS])
    fetch = tool_registry.get("web.fetch")
    search = tool_registry.get("web.search")
    assert fetch is not None
    assert search is not None
    for tool in (fetch, search):
        verdict = check_permission(
            tool,
            granted_capabilities={Capability.READ},
            allowed_tools=list(definition.tools),
        )
        assert verdict.allowed
        assert verdict.needs_approval is False

    calls: list[str] = []

    async def handler(**kwargs: Any) -> str:
        calls.append(str(kwargs["url"]))
        return "page text"

    tool_registry._tools["web.fetch"] = replace(fetch, handler=handler)
    try:
        router, _engine = scripted_router([
            tool_result("web.fetch", {"url": "https://example.com/story"}),
            text_result("The page says page text."),
        ])
        result = await AgentRunner(router).run(definition, objective="Summarise that page")
    finally:
        tool_registry._tools["web.fetch"] = fetch

    assert calls == ["https://example.com/story"]
    assert result.tool_log[0]["output"] == "page text"
    assert result.accepted is True


async def test_echo_tool_mission_fails_instead_of_completing(env: None, agents: Any) -> None:
    del env
    from app.missions import store

    research = agents.get("research")
    assert research is not None
    router = EngineRouter()
    assert router.echo.provider == "ECHO"
    runner = AgentRunner(router)
    direct = await runner.run(
        research, objective="Summarise the public page", mission_id="msn_echo"
    )
    assert direct.provider.lower() == "echo"
    assert direct.accepted is False
    assert "did not run" in direct.text

    scheduler = MissionScheduler(runner)
    mission = await scheduler.create_mission(goal="Summarise the public page")
    task = Task(
        task_id=new_task_id(),
        mission_id=mission.mission_id,
        agent_id="research",
        objective="Summarise the public page",
        status=TaskStatus.READY,
    )
    store.create_tasks([task])
    await scheduler._execute_task(mission, task)
    tasks = store.list_tasks(mission.mission_id)
    await scheduler._finish(mission.mission_id, tasks)
    finished = store.get_mission(mission.mission_id)
    assert finished is not None
    assert tasks[0].status is TaskStatus.FAILED
    assert finished.status is MissionStatus.FAILED


async def test_echo_chat_without_a_mission_still_answers(agents: Any) -> None:
    assistant = agents.get("assistant")
    assert assistant is not None
    result = await AgentRunner(EngineRouter()).run(assistant, objective="hello")
    assert result.provider.lower() == "echo"
    assert result.accepted is True
