"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    TodoCreateRequest,
    TodoUpdateRequest,
    TrackActiveRequest,
)
from app.core.timefmt import present_times
from app.todos import reminders as todo_reminders
from app.todos import store as todo_store
from app.todos.models import TodoError

log = logging.getLogger("jarvis")
router = APIRouter()



# --------------------------------------------------------------------------
# Todos
#
# Owner-facing, unlike missions: these are what Dhruv is doing, not what Jarvis
# is doing. Agents may file them (source="agent") but the focus rules in
# todos/store.py apply identically no matter who calls.
# --------------------------------------------------------------------------


@router.get("/api/v1/todos", tags=["todos"])
async def list_todos(
    _: Guarded,
    track: str = Query(default="", max_length=32),
    todo_status: str = Query(default="", max_length=16, alias="status"),
    active_only: bool = Query(default=False),
    include_done: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        todos = todo_store.list_todos(
            track=track or None,
            status=todo_status or None,
            active_only=active_only,
            include_done=include_done,
            limit=limit,
        )
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(todos), "todos": [present_times(t.to_dict()) for t in todos]}


@router.get("/api/v1/todos/next", tags=["todos"])
async def next_todo(_: Guarded) -> dict[str, Any]:
    """The one thing to do now, or an honest nothing.

    Deliberately singular. A ranked list of ten is still a decision, and making
    that decision repeatedly is the tax this endpoint removes.
    """
    todo = todo_store.next_todo()
    summary = todo_store.track_summary()
    return {
        "status": "success",
        "todo": present_times(todo.to_dict()) if todo else None,
        "active_tracks": summary["active_tracks"],
        "reason": summary["verdict"] if todo is None else "",
    }


@router.get("/api/v1/todos/summary", tags=["todos"])
async def todo_summary(_: Guarded) -> dict[str, Any]:
    return {"status": "success", **todo_store.track_summary()}


@router.post("/api/v1/todos", tags=["todos"], status_code=status.HTTP_201_CREATED)
async def create_todo(req: TodoCreateRequest, _: Guarded) -> dict[str, Any]:
    try:
        todo = todo_store.add(
            req.title,
            req.track,
            priority=req.priority,
            status=req.status,
            notes=req.notes,
            due_at=req.due_at,
            remind_at=req.remind_at,
            source=req.source,
        )
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "todo": present_times(todo.to_dict())}


@router.patch("/api/v1/todos/{todo_id}", tags=["todos"])
async def patch_todo(todo_id: str, req: TodoUpdateRequest, _: Guarded) -> dict[str, Any]:
    fields = req.model_dump(exclude_unset=True)
    try:
        todo = todo_store.update(todo_id, **fields)
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if todo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown todo_id.")
    return {"status": "success", "todo": present_times(todo.to_dict())}


@router.delete("/api/v1/todos/{todo_id}", tags=["todos"])
async def remove_todo(todo_id: str, _: Guarded) -> dict[str, Any]:
    if not todo_store.delete(todo_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown todo_id.")
    return {"status": "success", "todo_id": todo_id}


@router.post("/api/v1/todos/tracks/{track}", tags=["todos"])
async def set_track(track: str, req: TrackActiveRequest, _: Guarded) -> dict[str, Any]:
    """Activate or park a track.

    Returns 400 when the active limit is already reached. That refusal is the
    product, not an error — it names what is active so a real trade gets made.
    """
    try:
        result = todo_store.set_track_active(track, req.is_active, note=req.note)
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", **result}


@router.post("/api/v1/todos/reminders/sweep", tags=["todos"])
async def sweep_reminders(_: Guarded) -> dict[str, Any]:
    """Send any reminders that have come due. Idempotent; safe on a timer."""
    return {"status": "success", **await todo_reminders.sweep()}
