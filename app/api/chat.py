"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, status

# Tests reload app.agent.orchestrator per case. A bound name would keep the old instance.
import app.agent.orchestrator as orchestrator_module
from app.agent import prompts
from app.api.deps import Guarded
from app.api.schemas import (
    CommandRequest,
    SessionStartRequest,
)
from app.core.http_guard import client_failure_detail, enforce_rate_limit
from app.core.telemetry import telemetry
from app.services.websocket_manager import ws_manager

log = logging.getLogger("jarvis")
router = APIRouter()


@router.get("/api/v1/greeting", tags=["chat"])
async def greeting(_: Guarded) -> dict[str, Any]:
    """Time-aware greeting and the mood scale, so the client has no hardcoded copy."""
    return {
        "greeting": prompts.greeting_for(),
        "mood_scale": [
            {"score": score, "label": label, "emoji": emoji}
            for score, (label, emoji) in sorted(prompts.MOOD_SCALE.items())
        ],
        "degraded": orchestrator_module.orchestrator.engines.is_degraded,
    }


# --------------------------------------------------------------------------
# Core API
# --------------------------------------------------------------------------


@router.post("/api/v1/session/start", tags=["chat"], status_code=status.HTTP_201_CREATED)
async def start_session(req: SessionStartRequest, _: Guarded) -> dict[str, Any]:
    session_id = telemetry.start_session(client_type=req.client_type, user_agent=req.user_agent)
    await ws_manager.broadcast("session", f"Session started: {session_id}", session_id=session_id)
    return {"status": "success", "session_id": session_id}


@router.get("/api/v1/sessions", tags=["chat"])
async def list_sessions(_: Guarded, limit: int = 30) -> dict[str, Any]:
    """Return recent conversation sessions for Gemini-style chat history."""
    return {"status": "success", "sessions": telemetry.list_sessions(limit=limit)}


@router.get("/api/v1/session/{session_id}", tags=["chat"])
async def get_session(session_id: str, _: Guarded) -> dict[str, Any]:
    """Cheap existence check so the client can reuse a stored session across
    reloads without spending an LLM call to find out whether it still exists."""
    return {"status": "success", "session_id": session_id, "exists": telemetry.session_exists(session_id)}


@router.get("/api/v1/session/{session_id}/turns", tags=["chat"])
async def get_session_turns(session_id: str, _: Guarded, limit: int = 100) -> dict[str, Any]:
    """Return saved user/assistant turns for a conversation session."""
    if not telemetry.session_exists(session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id.")
    return {
        "status": "success",
        "session_id": session_id,
        "turns": telemetry.list_turns(session_id, limit=limit),
    }


@router.post("/api/v1/command", tags=["chat"])
async def execute_command(req: CommandRequest, _: Guarded) -> dict[str, Any]:
    """Main turn endpoint: route, complete, log, return."""
    if not telemetry.session_exists(req.session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id. Start a session first.")

    # After the cheap existence check, before the model call. A missing
    # session must not burn the window.
    enforce_rate_limit("llm")
    try:
        turn = await orchestrator_module.orchestrator.run_turn(
            session_id=req.session_id,
            user_prompt=req.prompt,
            intent_override=req.intent_override,
            mode=req.mode,
        )
    except Exception as exc:
        log.exception("command failed")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, client_failure_detail("Engine failure", exc)) from exc

    return {
        "status": "success",
        "trajectory_id": turn.trajectory_id,
        "intent": turn.intent,
        "response": turn.response,
        "provider": turn.provider,
        "model": turn.model,
        "latency_ms": turn.latency_ms,
        "degraded": turn.degraded,
        "mission_id": turn.mission_id,
        "persona_version": turn.persona_version,
        "route": turn.route,
        "escalations": turn.escalations,
        "truncated": turn.truncated,
        "memory_candidate_id": turn.memory_candidate_id,
        "mode": turn.mode,
        "stop_reason": turn.stop_reason,
    }
