"""Owner APIs for reviewable memory, episodes, and procedures."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.brain import candidates, episodes, procedures
from app.brain.evaluate import CASES
from app.brain.persona import load, render
from app.core.security import require_passcode

router = APIRouter(dependencies=[Depends(require_passcode)])


class CandidateFix(BaseModel):
    value: str = Field(min_length=1, max_length=4000)


class ProcedureBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=2000)
    preconditions: str = Field(default="", max_length=500)
    inputs: str = Field(default="", max_length=500)
    tool_allowlist: list[str] = Field(default_factory=list, max_length=20)
    success: str = Field(default="", max_length=500)
    reply: str = Field(default="", max_length=2000)
    deterministic: bool = False
    source_mission_id: str = Field(default="", max_length=80)
    status: str = "reviewed"


def _candidate_error(exc: candidates.CandidateError) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


@router.get("/memory/candidates", tags=["memory"])
async def list_candidates(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return {"status": "success", "candidates": candidates.list_open(limit=limit)}


@router.post("/memory/candidates/{candidate_id}/accept", tags=["memory"])
async def accept_candidate(candidate_id: str) -> dict[str, Any]:
    try:
        row = candidates.accept(candidate_id)
    except candidates.CandidateError as exc:
        raise _candidate_error(exc) from exc
    return {"status": "success", "candidate": row}


@router.post("/memory/candidates/{candidate_id}/reject", tags=["memory"])
async def reject_candidate(candidate_id: str) -> dict[str, Any]:
    try:
        row = candidates.reject(candidate_id)
    except candidates.CandidateError as exc:
        raise _candidate_error(exc) from exc
    return {"status": "success", "candidate": row}


@router.post("/memory/candidates/{candidate_id}/correct", tags=["memory"])
async def correct_candidate(candidate_id: str, body: CandidateFix) -> dict[str, Any]:
    try:
        row = candidates.correct(candidate_id, body.value)
    except candidates.CandidateError as exc:
        raise _candidate_error(exc) from exc
    return {"status": "success", "candidate": row}


@router.delete("/memory/candidates/{candidate_id}", tags=["memory"])
async def delete_candidate(candidate_id: str) -> dict[str, Any]:
    if not candidates.delete(candidate_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown candidate.")
    return {"status": "success", "candidate_id": candidate_id}


@router.get("/brain/episodes", tags=["brain"])
async def list_episode_rows(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return {"status": "success", "episodes": episodes.list_episodes(limit=limit)}


@router.post("/brain/episodes/consolidate", tags=["brain"])
async def consolidate(session_id: str = Query(default="", max_length=100)) -> dict[str, Any]:
    if session_id:
        episode = episodes.consolidate_session(session_id)
        return {"status": "success", "episode": episode}
    return {"status": "success", **episodes.consolidate_recent()}


@router.delete("/brain/episodes/{episode_id}", tags=["brain"])
async def delete_episode(episode_id: str) -> dict[str, Any]:
    if not episodes.delete(episode_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown episode.")
    return {"status": "success", "episode_id": episode_id}


@router.get("/brain/procedures", tags=["brain"])
async def list_procedure_rows() -> dict[str, Any]:
    return {"status": "success", "procedures": procedures.list_procedures()}


@router.post("/brain/procedures", tags=["brain"])
async def save_procedure(body: ProcedureBody) -> dict[str, Any]:
    try:
        row = procedures.save(
            name=body.name, summary=body.summary, preconditions=body.preconditions,
            inputs=body.inputs, tool_allowlist=body.tool_allowlist, success=body.success,
            reply=body.reply, deterministic=body.deterministic,
            source_mission_id=body.source_mission_id, status=body.status,
        )
    except procedures.ProcedureError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "procedure": row}


@router.post("/brain/procedures/match", tags=["brain"])
async def match_procedures(prompt: str = Query(min_length=1, max_length=2000)) -> dict[str, Any]:
    return {"status": "success", "matches": procedures.match(prompt)}


@router.get("/brain/persona", tags=["brain"])
async def persona_contract() -> dict[str, Any]:
    return {"status": "success", "persona": load()}


@router.get("/brain/evaluate", tags=["brain"])
async def evaluation_catalog() -> dict[str, Any]:
    """The versioned cases. Running them is a test, not a production request."""
    version, _text = render()
    return {
        "status": "success",
        "persona_version": version,
        "count": len(CASES),
        "cases": [
            {"id": case["id"], "category": case["category"], "title": case["title"]}
            for case in CASES
        ],
    }
