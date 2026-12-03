"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    SkillRequestStatus,
)
from app.gaps import store as gap_store
from app.gaps.store import GapError

log = logging.getLogger("jarvis")
router = APIRouter()



@router.get("/api/v1/skill-requests", tags=["skills"])
async def list_skill_requests(_: Guarded, status_filter: str = Query(default="", alias="status")) -> dict[str, Any]:
    try:
        requests = gap_store.list_requests(status_filter)
    except GapError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(requests), "requests": requests}


@router.patch("/api/v1/skill-requests/{request_id}", tags=["skills"])
async def update_skill_request(request_id: str, req: SkillRequestStatus, _: Guarded) -> dict[str, Any]:
    try:
        found = gap_store.set_status(request_id, req.status)
    except GapError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown skill request.")
    return {"status": "success", "request_id": request_id, "new_status": req.status}
