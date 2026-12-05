"""BE-FIX-06: planner falls back when validate_plan reports reasons."""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from app.agents.runner import AgentRunner
from app.missions.models import Budget
from app.missions.planner import plan_mission
from tests.conftest import scripted_router, text_result


def _plan_json(tasks: list[dict[str, Any]], notes: str = "") -> str:
    return json.dumps({"tasks": tasks, "notes": notes})


async def test_cyclic_plan_falls_back_to_single_task(
    agents: Any, caplog: pytest.LogCaptureFixture
) -> None:
    router, _ = scripted_router([
        text_result(_plan_json([
            {"id": "t1", "agent": "research", "objective": "A", "depends_on": ["t2"]},
            {"id": "t2", "agent": "research", "objective": "B", "depends_on": ["t1"]},
        ]))
    ])
    with caplog.at_level(logging.WARNING, logger="jarvis.planner"):
        tasks, notes = await plan_mission(
            mission_id="msn_1",
            goal="Do the thing",
            runner=AgentRunner(router),
            budget=Budget(),
        )
    assert len(tasks) == 1
    assert tasks[0].objective == "Do the thing"
    assert "cycle" in notes.lower() or "invalid" in notes.lower() or "validat" in notes.lower()
    assert any("validat" in r.message.lower() or "cycle" in r.message.lower() for r in caplog.records)


async def test_excessive_depth_falls_back_to_single_task(agents: Any) -> None:
    router, _ = scripted_router([
        text_result(_plan_json([
            {
                "id": "t1",
                "agent": "research",
                "objective": "Too deep",
                "depends_on": [],
                "depth": 99,
            }
        ]))
    ])
    tasks, notes = await plan_mission(
        mission_id="msn_1",
        goal="Keep it shallow",
        runner=AgentRunner(router),
        budget=Budget(max_depth=3),
    )
    assert len(tasks) == 1
    assert tasks[0].objective == "Keep it shallow"
    assert notes
