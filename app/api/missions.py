"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    MissionRequest,
)
from app.core.http_guard import enforce_rate_limit
from app.core.timefmt import present_times
from app.missions import store as mission_store
from app.missions.models import Budget
from app.missions.scheduler import scheduler

log = logging.getLogger("jarvis")
router = APIRouter()



# --------------------------------------------------------------------------
# Missions
# --------------------------------------------------------------------------


def _task_payload(task: Any) -> dict[str, Any]:
    return present_times(
        {
            "task_id": task.task_id,
            "agent_id": task.agent_id,
            "correlation_id": task.correlation_id,
            "objective": task.objective,
            "status": task.status.value,
            "depends_on": task.depends_on,
            "result": task.result,
            "error": task.error,
            "attempts": task.attempts,
            "tokens": task.total_tokens,
            "tool_calls": task.tool_calls,
            "created_at": task.created_at,
        }
    )


def _mission_payload(mission: Any, tasks: list[Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mission_id": mission.mission_id,
        "correlation_id": mission.correlation_id,
        "goal": mission.goal,
        "status": mission.status.value,
        "summary": mission.summary,
        "error": mission.error,
        "budget": mission.budget.as_dict(),
        "created_at": mission.created_at,
        "updated_at": mission.updated_at,
    }
    if tasks is not None:
        done = sum(1 for t in tasks if t.is_terminal)
        payload["tasks"] = [_task_payload(t) for t in tasks]
        payload["progress"] = {
            "total": len(tasks),
            "done": done,
            "percent": round(100 * done / len(tasks)) if tasks else 0,
        }
    return present_times(payload)


@router.post("/api/v1/missions", tags=["missions"], status_code=status.HTTP_201_CREATED)
async def create_mission(req: MissionRequest, _: Guarded) -> dict[str, Any]:
    """Create a mission and start it in the background."""
    # The planner and the agents are the expensive part. Refuse before
    # create_mission so a flood never opens a mission row.
    enforce_rate_limit("mission")
    mission = await scheduler.create_mission(
        goal=req.goal,
        session_id=req.session_id,
        budget=Budget.from_dict(req.budget) if req.budget else None,
    )
    scheduler.start(mission.mission_id)

    if req.wait_seconds:
        try:
            await scheduler.wait_for(mission.mission_id, timeout=req.wait_seconds)
        except TimeoutError:
            pass   # still running; the client polls or watches the WebSocket

    refreshed = mission_store.get_mission(mission.mission_id) or mission
    return {"status": "success", **_mission_payload(refreshed, mission_store.list_tasks(mission.mission_id))}


@router.get("/api/v1/missions", tags=["missions"])
async def list_missions(_: Guarded, limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
    missions = mission_store.list_missions(limit=limit)
    return {"status": "success", "count": len(missions), "missions": [_mission_payload(m) for m in missions]}


@router.get("/api/v1/missions/{mission_id}", tags=["missions"])
async def get_mission(mission_id: str, _: Guarded) -> dict[str, Any]:
    mission = mission_store.get_mission(mission_id)
    if mission is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown mission_id.")
    return {"status": "success", **_mission_payload(mission, mission_store.list_tasks(mission_id))}


@router.get("/api/v1/missions/{mission_id}/messages", tags=["missions"])
async def get_mission_messages(mission_id: str, _: Guarded) -> dict[str, Any]:
    """The audited message bus for one mission -- who asked what of whom."""
    if mission_store.get_mission(mission_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown mission_id.")
    messages = mission_store.list_messages(mission_id)
    return {"status": "success", "count": len(messages), "messages": messages}


@router.post("/api/v1/missions/{mission_id}/cancel", tags=["missions"])
async def cancel_mission(mission_id: str, _: Guarded) -> dict[str, Any]:
    if not await scheduler.cancel(mission_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown or already-finished mission.")
    return {"status": "success", "mission_id": mission_id}
