"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.api.deps import Guarded
from app.api.schemas import (
    FeedbackRequest,
)
from app.core import usage as usage_ledger
from app.core.telemetry import telemetry
from app.services.websocket_manager import ws_manager

log = logging.getLogger("jarvis")
feedback_router = APIRouter()

usage_router = APIRouter()



@feedback_router.post("/api/v1/feedback", tags=["telemetry"])
async def record_feedback(req: FeedbackRequest, _: Guarded) -> dict[str, Any]:
    """Attach a reward signal to a turn -- the preference data for later tuning."""
    try:
        stored = telemetry.record_feedback(req.trajectory_id, req.rating, reason=req.reason)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if not stored:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown trajectory_id.")
    await ws_manager.broadcast(
        "feedback",
        f"Reward {req.rating:+d} recorded for {req.trajectory_id}",
        trajectory_id=req.trajectory_id,
        rating=req.rating,
    )
    return {
        "status": "success",
        "trajectory_id": req.trajectory_id,
        "rating": req.rating,
        "reason": req.reason.strip().lower(),
    }


@usage_router.get("/api/usage", tags=["telemetry"])
async def api_usage(
    _: Guarded,
    day: str = Query(default="", max_length=10),
    mission_id: str = Query(default="", max_length=80),
) -> dict[str, Any]:
    """Token and estimated-cost breakdowns for the day, each agent, and each mission.

    `day` is a UTC date, YYYY-MM-DD. Omit it and the agent and mission
    breakdowns are for today, while `daily` still lists every day on record.
    """
    if day and len(day) != 10:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "day must be YYYY-MM-DD")
    try:
        body = usage_ledger.report(day=day, mission_id=mission_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "day must be YYYY-MM-DD") from exc
    return {"status": "success", **body}


@usage_router.get("/api/v1/telemetry/stats", tags=["telemetry"])
async def telemetry_stats(_: Guarded) -> dict[str, Any]:
    return {"status": "success", **telemetry.stats()}


@usage_router.get("/api/v1/dataset/export", tags=["telemetry"])
async def export_dataset(_: Guarded) -> StreamingResponse:
    """Download logged trajectories as ShareGPT JSONL.

    Feeds straight into Unsloth / Axolotl / LLaMA-Factory.
    """
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return StreamingResponse(
        telemetry.iter_sharegpt_jsonl(),
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="jarvis-dataset-{stamp}.jsonl"'},
    )
