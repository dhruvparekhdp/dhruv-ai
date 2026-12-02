"""Authenticated owner endpoints for reviewing Claude export memories."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel
from starlette.datastructures import UploadFile

from app.brain import candidates
from app.core.security import require_passcode
from app.imports import claude_export, datasets

router = APIRouter(dependencies=[Depends(require_passcode)])


class DeleteBatchRequest(BaseModel):
    confirm: bool = False


@router.post("/datasets/import", tags=["datasets"], status_code=status.HTTP_202_ACCEPTED)
async def import_dataset(request: Request, background: BackgroundTasks) -> dict[str, Any]:
    """Queue text files for local indexing; no model/API provider is called."""
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "multipart/form-data":
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Expected multipart files.")
    form = None
    try:
        form = await request.form()
        uploads: list[UploadFile] = []
        for _, value in form.multi_items():
            if isinstance(value, UploadFile):
                uploads.append(value)
        if not uploads:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose one or more files.")
        if len(uploads) > datasets.MAX_ARCHIVE_FILES:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Too many files.")
        files: list[tuple[str, bytes]] = []
        total_bytes = 0
        for upload in uploads:
            content = await upload.read(datasets.MAX_UPLOAD_BYTES + 1)
            if len(content) > datasets.MAX_UPLOAD_BYTES:
                raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "A file exceeds the 64 MB file limit.")
            files.append((upload.filename or "uploaded-file", content))
            total_bytes += len(content)
        label = f"{len(files)} file dataset" if len(files) > 1 else (files[0][0])
        batch_id = datasets.create_batch(label, len(files), total_bytes)
        background.add_task(datasets.process_batch, batch_id, files)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Could not read the uploaded files.") from exc
    finally:
        if form is not None:
            await form.close()
    return {"status": "queued", "batch_id": batch_id, "files_total": len(files), "bytes_total": total_bytes}


@router.get("/datasets", tags=["datasets"])
async def list_datasets() -> dict[str, Any]:
    return {"status": "success", "datasets": datasets.list_batches()}


@router.get("/datasets/search", tags=["datasets"])
async def search_datasets(q: str, limit: int = 10) -> dict[str, Any]:
    if not q.strip() or len(q) > 500:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Enter a query of 1-500 characters.")
    return {"status": "success", "results": datasets.search(q, limit)}


@router.get("/datasets/{batch_id}/issues", tags=["datasets"])
async def list_dataset_issues(batch_id: str) -> dict[str, Any]:
    if datasets.get_batch(batch_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found.")
    return {"status": "success", "issues": datasets.list_issues(batch_id)}


@router.get("/datasets/{batch_id}", tags=["datasets"])
async def get_dataset(batch_id: str) -> dict[str, Any]:
    row = datasets.get_batch(batch_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found.")
    return {"status": "success", "dataset": row}


@router.delete("/datasets/{batch_id}", tags=["datasets"])
async def delete_dataset(batch_id: str, body: DeleteBatchRequest) -> dict[str, Any]:
    if not body.confirm:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Set confirm=true to remove this dataset and its indexed chunks.",
        )
    try:
        if not datasets.delete_batch(batch_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Dataset not found.")
    except datasets.DatasetError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "batch_id": batch_id, "removed": True}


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
