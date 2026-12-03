"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

# Tests reload app.agent.orchestrator per case. A bound name would keep the old instance.
import app.agent.orchestrator as orchestrator_module
from app.agent import prompts
from app.api.deps import Guarded
from app.api.schemas import (
    MoodRequest,
)
from app.core.http_guard import client_failure_detail, enforce_rate_limit
from app.core.telemetry import telemetry

log = logging.getLogger("jarvis")
router = APIRouter()


@router.post("/api/v1/mood", tags=["mood"])
async def mood_checkin(req: MoodRequest, _: Guarded) -> dict[str, Any]:
    """Record a mood check-in and reply to it."""
    if not telemetry.session_exists(req.session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id. Start a session first.")

    enforce_rate_limit("llm")
    try:
        turn, checkin_id = await orchestrator_module.orchestrator.run_mood_checkin(
            session_id=req.session_id, score=req.score, note=req.note
        )
    except Exception as exc:
        log.exception("mood check-in failed")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, client_failure_detail("Engine failure", exc)) from exc

    return {
        "status": "success",
        "checkin_id": checkin_id,
        "trajectory_id": turn.trajectory_id,
        "score": req.score,
        "label": prompts.mood_label(req.score),
        "emoji": prompts.mood_emoji(req.score),
        "response": turn.response,
        "provider": turn.provider,
        "latency_ms": turn.latency_ms,
        "degraded": turn.degraded,
    }


@router.get("/api/v1/mood/history", tags=["mood"])
async def mood_history(_: Guarded, limit: int = Query(default=30, ge=1, le=365)) -> dict[str, Any]:
    entries = telemetry.mood_history(limit=limit)
    scores = [e["mood_score"] for e in entries]
    return {
        "status": "success",
        "count": len(entries),
        "average": round(sum(scores) / len(scores), 2) if scores else None,
        "entries": entries,
    }
