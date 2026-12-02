"""Authenticated owner endpoints for reviewing Claude export memories."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.brain import candidates
from app.core.security import require_passcode
from app.imports import claude_export

router = APIRouter(dependencies=[Depends(require_passcode)])


class DeleteBatchRequest(BaseModel):
    confirm: bool = False


def _archive_error(exc: claude_export.ArchiveError) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))


@router.post("/imports/claude/preview", tags=["imports"])
async def preview_claude_export(request: Request) -> dict[str, Any]:
    """Preview a bounded ZIP. User statements become candidates; assistant text is excluded."""
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type not in {"application/zip", "application/x-zip-compressed"}:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Expected a ZIP archive.")
    try:
        preview = claude_export.load_preview(await request.body())
        rows = claude_export.list_batch(preview["batch_id"])
    except claude_export.ArchiveError as exc:
        raise _archive_error(exc) from exc

    proposals = [
        {
            "candidate_id": row["candidate_id"],
            "status": row["status"],
            "candidate_type": row["candidate_type"],
            "sensitivity": row["sensitivity"],
            "confidence": row["confidence"],
            "text": row["value"],
        }
        for row in rows
        if row["status"] == "proposed"
    ]
    return {
        "status": "success",
        "batch_id": preview["batch_id"],
        "proposal_count": len(proposals),
        "quarantined_count": sum(
            item["status"] == "quarantined" for item in preview["proposals"]
        ),
        "proposals": proposals,
        "note": "Nothing is saved as a memory fact until you accept a proposal.",
    }


@router.get("/imports/claude/{batch_id}", tags=["imports"])
async def get_claude_import(batch_id: str) -> dict[str, Any]:
    try:
        rows = claude_export.list_batch(batch_id)
    except claude_export.ArchiveError as exc:
        raise _archive_error(exc) from exc
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Import batch not found.")
    return {
        "status": "success",
        "batch_id": batch_id,
        "proposals": [
            {
                "candidate_id": row["candidate_id"],
                "status": row["status"],
                "candidate_type": row["candidate_type"],
                "sensitivity": row["sensitivity"],
                "confidence": row["confidence"],
                "text": row["value"],
            }
            for row in rows
        ],
    }


@router.post("/imports/claude/candidates/{candidate_id}/accept", tags=["imports"])
async def accept_claude_candidate(candidate_id: str) -> dict[str, Any]:
    try:
        row = claude_export.accept_proposal(candidate_id)
    except claude_export.ArchiveError as exc:
        raise _archive_error(exc) from exc
    except candidates.CandidateError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {
        "status": "success",
        "candidate": {
            "candidate_id": row["candidate_id"],
            "status": row["status"],
            "text": row["value"],
        },
    }


@router.delete("/imports/claude/{batch_id}", tags=["imports"])
async def delete_claude_import(batch_id: str, body: DeleteBatchRequest) -> dict[str, Any]:
    if not body.confirm:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Set confirm=true to delete this batch and any accepted memories from it.",
        )
    try:
        removed = claude_export.delete_batch(batch_id)
    except claude_export.ArchiveError as exc:
        raise _archive_error(exc) from exc
    return {"status": "success", "batch_id": batch_id, "removed": removed}
