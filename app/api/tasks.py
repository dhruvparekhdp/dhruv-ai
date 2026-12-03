"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    WorkTaskCreateRequest,
    WorkTaskUpdateRequest,
)
from app.core.timefmt import present_times
from app.work_tasks import store as work_task_store
from app.work_tasks.models import TaskError

log = logging.getLogger("jarvis")
router = APIRouter()

# Personal tasks
#
# Not mission steps and not the focus-todo list. Agents can only suggest.
# --------------------------------------------------------------------------


@router.get("/api/v1/tasks", tags=["tasks"])
async def list_work_tasks(
    _: Guarded,
    task_status: str = Query(default="", max_length=16, alias="status"),
    tag: str = Query(default="", max_length=32),
    include_done: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        tasks = work_task_store.list_tasks(
            status=task_status or None,
            tag=tag or None,
            include_done=include_done,
            limit=limit,
        )
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(tasks), "tasks": [present_times(item.to_dict()) for item in tasks]}


@router.post("/api/v1/tasks", tags=["tasks"], status_code=status.HTTP_201_CREATED)
async def create_work_task(req: WorkTaskCreateRequest, _: Guarded) -> dict[str, Any]:
    try:
        task = work_task_store.create(
            req.title,
            actor="user",
            notes=req.notes,
            due_at=req.due_at,
            priority=req.priority,
            tags=req.tags,
            recurrence=req.recurrence,
            link_kind=req.link_kind,
            link_id=req.link_id,
        )
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "task": present_times(task.to_dict())}


@router.get("/api/v1/tasks/{task_id}", tags=["tasks"])
async def get_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    task = work_task_store.get(task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task": present_times(task.to_dict())}


@router.patch("/api/v1/tasks/{task_id}", tags=["tasks"])
async def patch_work_task(task_id: str, req: WorkTaskUpdateRequest, _: Guarded) -> dict[str, Any]:
    try:
        task = work_task_store.update(task_id, **req.model_dump(exclude_unset=True))
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task": present_times(task.to_dict())}


@router.delete("/api/v1/tasks/{task_id}", tags=["tasks"])
async def delete_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    if not work_task_store.delete(task_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task_id": task_id}


@router.post("/api/v1/tasks/{task_id}/accept", tags=["tasks"])
async def accept_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    try:
        task = work_task_store.accept(task_id)
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task": present_times(task.to_dict())}


@router.post("/api/v1/tasks/{task_id}/complete", tags=["tasks"])
async def complete_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    try:
        result = work_task_store.complete(task_id)
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    done, nxt = result
    return {
        "status": "success",
        "task": present_times(done.to_dict()),
        "next_task": present_times(nxt.to_dict()) if nxt else None,
}
