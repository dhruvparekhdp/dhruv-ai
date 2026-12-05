"""Sprint S7: truthful mission state machine, idempotency, approvals, workshop guard."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.agent.engines import EngineRouter
from app.agents.runner import AgentRunner
from app.missions import store
from app.missions.models import (
    ApprovalDecision,
    Mission,
    MissionStatus,
    Task,
    TaskStatus,
    new_mission_id,
    new_task_id,
)
from app.missions.scheduler import MissionScheduler
from app.workshop.guard import (
    WorkshopRefusedError,
    allow_clone,
    refuse_publish,
    workspace_dir,
)
from app.workspaces import access as workspace_access
from app.workspaces.models import Workspace, WorkspaceError, WorkspaceState
from app.workspaces.urls import validate_public_url
from tests.conftest import text_result


def _plan_json(tasks: list[dict[str, Any]], notes: str = "") -> str:
    return json.dumps({"tasks": tasks, "notes": notes})


# --- 1. Truthful mission/task state machine -------------------------------


async def test_partial_task_failure_marks_mission_failed_not_completed(agents: Any) -> None:
    """A mission with one succeeded task and one failed task must NOT be COMPLETED."""

    class PartialBoom:
        provider = "SCRIPTED"
        model = "scripted-test"

        def __init__(self) -> None:
            self.calls = 0

        def chat(
            self,
            messages: list[dict[str, Any]],
            tools: list[dict[str, Any]] | None = None,
            max_tokens: int = 1200,
        ) -> Any:
            self.calls += 1
            if self.calls == 1:
                return text_result(
                    _plan_json([
                        {"id": "t1", "agent": "assistant", "objective": "ok step", "depends_on": []},
                        {"id": "t2", "agent": "assistant", "objective": "bad step", "depends_on": []},
                    ])
                )
            prompt = str(messages)
            if "bad step" in prompt:
                raise RuntimeError("model backend failed")
            return text_result("ok step done")

        def complete(self, s: str, u: str) -> Any:
            return self.chat([])

    router = EngineRouter()
    router.groq = router.gemini = None
    router.echo = PartialBoom()  # type: ignore[assignment]

    scheduler = MissionScheduler(AgentRunner(router))
    mission = await scheduler.create_mission(goal="Two independent steps")
    scheduler.start(mission.mission_id)
    await scheduler.wait_for(mission.mission_id, timeout=20)

    finished = store.get_mission(mission.mission_id)
    assert finished is not None
    tasks = {t.objective: t for t in store.list_tasks(mission.mission_id)}

    assert tasks["ok step"].status is TaskStatus.SUCCESS
    assert tasks["bad step"].status is TaskStatus.FAILED
    assert finished.status is MissionStatus.FAILED
    assert "did not succeed" in finished.error


async def test_failed_model_does_not_masquerade_as_success(agents: Any) -> None:
    """When the runner raises, the task is FAILED and the mission is FAILED."""

    class AlwaysFails:
        provider = "SCRIPTED"
        model = "scripted-test"

        def chat(
            self,
            messages: list[dict[str, Any]],
            tools: list[dict[str, Any]] | None = None,
            max_tokens: int = 1200,
        ) -> Any:
            raise RuntimeError("provider unavailable")

        def complete(self, s: str, u: str) -> Any:
            raise RuntimeError("provider unavailable")

    router = EngineRouter()
    router.groq = router.gemini = None
    router.echo = AlwaysFails()  # type: ignore[assignment]

    scheduler = MissionScheduler(AgentRunner(router))
    mission = await scheduler.create_mission(goal="Will fail cleanly")
    scheduler.start(mission.mission_id)
    await scheduler.wait_for(mission.mission_id, timeout=20)

    finished = store.get_mission(mission.mission_id)
    assert finished is not None
    tasks = store.list_tasks(mission.mission_id)

    assert len(tasks) == 1
    assert tasks[0].status is TaskStatus.FAILED
    assert "provider unavailable" in tasks[0].error
    assert finished.status is MissionStatus.FAILED


# --- 2. Idempotent retry does not duplicate side effects ------------------


async def test_idempotent_retry_skips_duplicate_side_effect(agents: Any) -> None:
    """A retried task with an already-succeeded idempotency key does not re-run."""
    side_effects: list[str] = []

    class CountingEngine:
        provider = "SCRIPTED"
        model = "scripted-test"

        def chat(
            self,
            messages: list[dict[str, Any]],
            tools: list[dict[str, Any]] | None = None,
            max_tokens: int = 1200,
        ) -> Any:
            side_effects.append("executed")
            return text_result("side effect done")

        def complete(self, s: str, u: str) -> Any:
            return self.chat([])

    router = EngineRouter()
    router.groq = router.gemini = None
    router.echo = CountingEngine()  # type: ignore[assignment]

    mission_id = new_mission_id()
    mission = Mission(mission_id=mission_id, goal="Idempotent work", status=MissionStatus.RUNNING)
    store.create_mission(mission)

    first = Task(
        task_id=new_task_id(),
        mission_id=mission_id,
        agent_id="assistant",
        objective="Apply once",
        status=TaskStatus.READY,
        idempotency_key="assistant:apply-once",
    )
    retry = Task(
        task_id=new_task_id(),
        mission_id=mission_id,
        agent_id="assistant",
        objective="Apply once",
        status=TaskStatus.READY,
        idempotency_key="assistant:apply-once",
    )
    store.create_tasks([first, retry])

    scheduler = MissionScheduler(AgentRunner(router))
    await scheduler._execute_task(mission, first)
    await scheduler._execute_task(mission, retry)

    assert len(side_effects) == 1
    retry_row = store.get_task(retry.task_id)
    assert retry_row is not None
    assert retry_row.status is TaskStatus.SUCCESS
    assert retry_row.result == "side effect done"
    assert "deduplicated" in retry_row.error


# --- 3. Approval lifecycle ------------------------------------------------


def test_approval_approve_and_single_use_replay_rejection(agents: Any) -> None:
    mission_id = new_mission_id()
    store.create_mission(Mission(mission_id=mission_id, goal="approve once"))
    args = {"scope": "user", "key": "city"}
    approval_id = store.create_approval(
        mission_id=mission_id,
        task_id="task_1",
        agent_id="memory",
        tool_name="memory.forget",
        tool_arguments=args,
        risk="DANGEROUS",
    )

    assert store.decide_approval(approval_id, ApprovalDecision.APPROVED) is True
    # First consumption succeeds.
    assert (
        store.consume_approval(
            approval_id,
            tool_name="memory.forget",
            tool_arguments=args,
            mission_id=mission_id,
        )
        is None
    )
    # Single-use replay is rejected.
    replay = store.consume_approval(
        approval_id,
        tool_name="memory.forget",
        tool_arguments=args,
        mission_id=mission_id,
    )
    assert replay == "approval was already used"


def test_approval_reject_blocks_consumption_and_cannot_be_overturned(agents: Any) -> None:
    mission_id = new_mission_id()
    store.create_mission(Mission(mission_id=mission_id, goal="reject"))
    args = {"command": "rm -rf /tmp/demo"}
    approval_id = store.create_approval(
        mission_id=mission_id,
        task_id="task_1",
        agent_id="assistant",
        tool_name="shell.exec",
        tool_arguments=args,
        risk="DANGEROUS",
    )

    assert store.decide_approval(approval_id, ApprovalDecision.DENIED) is True
    assert store.decide_approval(approval_id, ApprovalDecision.APPROVED) is False
    reason = store.consume_approval(
        approval_id,
        tool_name="shell.exec",
        tool_arguments=args,
        mission_id=mission_id,
    )
    assert reason == "approval was not granted"


def test_approval_expiry_rejects_consumption(agents: Any) -> None:
    mission_id = new_mission_id()
    store.create_mission(Mission(mission_id=mission_id, goal="expire"))
    args = {"scope": "user", "key": "old"}
    past = (datetime.now(UTC) - timedelta(seconds=5)).isoformat(timespec="microseconds")
    approval_id = store.create_approval(
        mission_id=mission_id,
        task_id="task_1",
        agent_id="memory",
        tool_name="memory.forget",
        tool_arguments=args,
        risk="DANGEROUS",
        expires_at=past,
    )

    assert store.decide_approval(approval_id, ApprovalDecision.APPROVED) is True
    reason = store.consume_approval(
        approval_id,
        tool_name="memory.forget",
        tool_arguments=args,
        mission_id=mission_id,
    )
    assert reason == "approval has expired"


def test_approval_rejects_tampered_arguments(agents: Any) -> None:
    mission_id = new_mission_id()
    store.create_mission(Mission(mission_id=mission_id, goal="hash check"))
    approval_id = store.create_approval(
        mission_id=mission_id,
        task_id="task_1",
        agent_id="memory",
        tool_name="memory.forget",
        tool_arguments={"scope": "user", "key": "city"},
        risk="DANGEROUS",
    )
    assert store.decide_approval(approval_id, ApprovalDecision.APPROVED) is True
    reason = store.consume_approval(
        approval_id,
        tool_name="memory.forget",
        tool_arguments={"scope": "user", "key": "other"},
        mission_id=mission_id,
    )
    assert reason == "approval was for a different action"


# --- 4. Project workshop guard --------------------------------------------


@pytest.mark.parametrize("action", ["push", "pull_request", "merge", "deploy"])
def test_workshop_guard_refuses_publish_actions(action: str) -> None:
    with pytest.raises(WorkshopRefusedError):
        refuse_publish(action)


def test_workshop_guard_allows_local_actions() -> None:
    refuse_publish("diff")
    refuse_publish("status")


def test_workshop_guard_refuses_non_allowlisted_clone_host() -> None:
    assert allow_clone("https://github.com/dhruvparekhdp/dhruv-ai.git") == "github.com"
    assert allow_clone("https://www.github.com/dhruvparekhdp/dhruv-ai.git") == "github.com"
    assert (
        allow_clone("https://gitlab.com/owner/repo.git", allowlist={"gitlab.com"})
        == "gitlab.com"
    )

    with pytest.raises(WorkshopRefusedError):
        allow_clone("https://evil.example/owner/repo.git")
    with pytest.raises(WorkshopRefusedError):
        allow_clone("https://gitlab.com/owner/repo.git")


@pytest.mark.parametrize("bad_id", ["", "..", "../escape", "sub/dir", "a..b"])
def test_workshop_guard_refuses_path_traversal(tmp_path: Path, bad_id: str) -> None:
    with pytest.raises(WorkshopRefusedError):
        workspace_dir(tmp_path, bad_id)


def test_workshop_guard_resolves_valid_workspace_inside_root(tmp_path: Path) -> None:
    resolved = workspace_dir(tmp_path, "proj-alpha")
    assert resolved == (tmp_path / "proj-alpha").resolve()
    assert tmp_path.resolve() in resolved.parents


def test_workspace_url_and_grant_policy_refuse_disallowed_hosts_and_publish(
    tmp_path: Path,
) -> None:
    assert validate_public_url("https://github.com/dhruvparekhdp/dhruv-ai") == (
        "https://github.com/dhruvparekhdp/dhruv-ai"
    )
    with pytest.raises(WorkspaceError):
        validate_public_url("https://evil.example/owner/repo")
    with pytest.raises(WorkspaceError):
        validate_public_url("http://github.com/owner/repo")

    ws = Workspace(
        workspace_id="ws_1",
        mission_id="msn_1",
        task_id="task_1",
        source_url="https://github.com/dhruvparekhdp/dhruv-ai",
        source_repo_id="dhruvparekhdp/dhruv-ai",
        source_revision="HEAD",
        task_branch="task/1",
        sandbox_runtime="local",
        cleanup_state="active",
        root_path=str(tmp_path / "ws_1"),
        state=WorkspaceState.READY,
        created_at="2026-12-04T00:00:00+00:00",
        updated_at="2026-12-04T00:00:00+00:00",
    )
    for forbidden in ("push", "pull_request", "merge", "release"):
        with pytest.raises(WorkspaceError):
            workspace_access.grant(ws, forbidden)
