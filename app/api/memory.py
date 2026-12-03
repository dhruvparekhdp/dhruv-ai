"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    MemoryUpdateRequest,
    MemoryWriteRequest,
)
from app.core.timefmt import present_times
from app.memory import search as memory_search
from app.memory import store as memory_store

log = logging.getLogger("jarvis")
router = APIRouter()



# --------------------------------------------------------------------------
# Memory
# --------------------------------------------------------------------------


@router.get("/api/v1/memory", tags=["memory"])
async def list_memory(
    _: Guarded,
    scope: str = Query(default="", max_length=16),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    """Everything Jarvis believes, for the Memory panel.

    A confidently recalled wrong fact is worse than no memory, so this is
    deliberately browsable and editable rather than opaque.
    """
    try:
        entries = [present_times(entry) for entry in memory_store.list_all(scope=scope, limit=limit)]
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(entries), "entries": entries,
            "stats": memory_store.stats()}


@router.get("/api/v1/memory/search", tags=["memory"])
async def search_memory(
    _: Guarded,
    q: str = Query(min_length=1, max_length=1000),
    scope: str = Query(default="", max_length=16),
    scope_key: str = Query(default="", max_length=128),
    limit: int = Query(default=8, ge=1, le=50),
) -> dict[str, Any]:
    # Empty scope is the safe recall set. "all" is the owner's explicit browse.
    try:
        if scope == "all":
            outcome = memory_search.search(q, owner_all=True, limit=limit)
        elif scope == "mission" and not scope_key:
            outcome = memory_search.search(q, owner_mission=True, owner_inspect=True, limit=limit)
        else:
            outcome = memory_search.search(
                q, scope=scope, scope_key=scope_key, limit=limit,
            )
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    results = outcome.get("results")
    if isinstance(results, list):
        outcome["results"] = [present_times(row) if isinstance(row, dict) else row for row in results]
    return {"status": "success", "query": q, **outcome}


@router.post("/api/v1/memory", tags=["memory"], status_code=status.HTTP_201_CREATED)
async def write_memory(req: MemoryWriteRequest, _: Guarded) -> dict[str, Any]:
    try:
        entry = memory_store.write(
            req.scope, req.key, req.value,
            source="user",
            source_ref=req.source_ref,
            confidence=req.confidence,
            sensitivity=req.sensitivity,
            expires_at=req.expires_at,
        )
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "entry": present_times(entry)}


@router.put("/api/v1/memory/{entry_id}", tags=["memory"])
async def update_memory(entry_id: str, req: MemoryUpdateRequest, _: Guarded) -> dict[str, Any]:
    try:
        entry = memory_store.update_by_id(entry_id, req.value)
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown entry_id.")
    return {"status": "success", "entry": present_times(entry)}


@router.delete("/api/v1/memory/{entry_id}", tags=["memory"])
async def delete_memory(entry_id: str, _: Guarded) -> dict[str, Any]:
    """Direct deletion by the user.

    No approval gate here: the gate exists to hold *agents* accountable to the
    human, and the human is the one calling this.
    """
    if not memory_store.delete_by_id(entry_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown entry_id.")
    return {"status": "success", "entry_id": entry_id}


@router.post("/api/v1/memory/retention", tags=["memory"])
async def purge_memory(_: Guarded) -> dict[str, Any]:
    """Run the retention job: hard-delete entries whose expires_at has passed."""
    return {"status": "success", "purged": memory_store.purge_expired()}
