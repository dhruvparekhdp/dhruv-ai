"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    ProjectWorkspaceRequest,
    WorkspaceCheckRequest,
    WorkspaceChecksRequest,
    WorkspaceCleanupRequest,
    WorkspaceGrantRequest,
    WorkspaceIntakeRequest,
    WorkspacePatchRequest,
)
from app.workspaces import access as workspace_access
from app.workspaces import changes as workspace_changes
from app.workspaces import checks as workspace_checks
from app.workspaces import inspect as workspace_inspector
from app.workspaces import intake as workspace_intake
from app.workspaces import lifecycle as workspace_lifecycle
from app.workspaces import manager as workspace_manager
from app.workspaces import repair as workspace_repair
from app.workspaces import repo as workspace_repo
from app.workspaces import store as workspace_store
from app.workspaces.models import WorkspaceError

log = logging.getLogger("jarvis")
router = APIRouter()



# --------------------------------------------------------------------------
# Fleet
# --------------------------------------------------------------------------


@router.post("/api/v1/project-workspaces", tags=["project-workspaces"], status_code=status.HTTP_201_CREATED)
async def create_project_workspace(req: ProjectWorkspaceRequest, _: Guarded) -> dict[str, Any]:
    """Reserve a private empty workspace for an explicitly requested task.

    This endpoint does not clone a repository, download dependencies, or run
    code. Those actions require the later task-scoped permission flow.
    """
    try:
        workspace = workspace_manager.create_empty_workspace(
            mission_id=req.mission_id,
            task_id=req.task_id,
            source_url=req.source_url,
            source_repo_id=req.source_repo_id,
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "workspace": workspace.describe()}


@router.get("/api/v1/project-workspaces", tags=["project-workspaces"])
async def list_project_workspaces(
    _: Guarded,
    task_id: str = Query(min_length=1, max_length=100),
) -> dict[str, Any]:
    workspaces = workspace_store.list_for_task(task_id)
    return {
        "status": "success",
        "count": len(workspaces),
        "workspaces": [workspace.describe() for workspace in workspaces],
    }


@router.get("/api/v1/project-workspaces/{workspace_id}", tags=["project-workspaces"])
async def get_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = workspace_store.get(workspace_id)
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found.")
    return {"status": "success", "workspace": workspace.describe()}


@router.get("/api/v1/project-workspaces/{workspace_id}/inspect", tags=["project-workspaces"])
async def inspect_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = workspace_store.get(workspace_id)
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found.")
    if workspace.state.value != "READY":
        raise HTTPException(status.HTTP_409_CONFLICT, "Workspace is not ready for inspection.")
    try:
        summary = workspace_inspector.inspect_workspace(workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "inspection": summary}


@router.get("/api/v1/project-workspaces/{workspace_id}/read", tags=["project-workspaces"])
async def read_project_workspace_file(
    workspace_id: str,
    _: Guarded,
    path: str = Query(min_length=1, max_length=2048),
    start_line: int = Query(default=1, ge=1),
    line_count: int = Query(default=200, ge=1, le=500),
) -> dict[str, Any]:
    workspace = workspace_store.get(workspace_id)
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found.")
    if workspace.state.value != "READY":
        raise HTTPException(status.HTTP_409_CONFLICT, "Workspace is not ready for reading.")
    try:
        result = workspace_repo.read_file(
            workspace, path, start_line=start_line, line_count=line_count
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "file": result}


@router.get("/api/v1/project-workspaces/{workspace_id}/search", tags=["project-workspaces"])
async def search_project_workspace(
    workspace_id: str,
    _: Guarded,
    query: str = Query(min_length=1, max_length=300),
    file_glob: str = Query(default="", max_length=200),
    mode: str = Query(default="text", pattern="^(text|path|symbol)$"),
    max_results: int = Query(default=50, ge=1, le=100),
) -> dict[str, Any]:
    workspace = workspace_store.get(workspace_id)
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found.")
    if workspace.state.value != "READY":
        raise HTTPException(status.HTTP_409_CONFLICT, "Workspace is not ready for search.")
    try:
        result = workspace_repo.search_text(
            workspace, query, file_glob=file_glob, max_results=max_results, mode=mode,
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "search": result}


def _project_workspace(workspace_id: str) -> Any:
    workspace = workspace_store.get(workspace_id)
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found.")
    return workspace


@router.post("/api/v1/project-workspaces/{workspace_id}/grants", tags=["project-workspaces"])
async def grant_project_workspace(
    workspace_id: str, req: WorkspaceGrantRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        created = workspace_access.grant(workspace, req.category, ttl_seconds=req.ttl_seconds)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "grant": created}


@router.get("/api/v1/project-workspaces/{workspace_id}/grants", tags=["project-workspaces"])
async def list_project_workspace_grants(workspace_id: str, _: Guarded) -> dict[str, Any]:
    _project_workspace(workspace_id)
    return {"status": "success", "grants": workspace_access.list_grants(workspace_id)}


@router.post("/api/v1/project-workspaces/{workspace_id}/grants/{grant_id}/revoke", tags=["project-workspaces"])
async def revoke_project_workspace_grant(workspace_id: str, grant_id: str, _: Guarded) -> dict[str, Any]:
    _project_workspace(workspace_id)
    if not workspace_access.revoke(grant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Grant not found.")
    return {"status": "success", "grant_id": grant_id}


@router.post("/api/v1/project-workspaces/{workspace_id}/intake", tags=["project-workspaces"])
async def intake_project_workspace(
    workspace_id: str, req: WorkspaceIntakeRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = (
            workspace_intake.intake_local(workspace, req.local_path)
            if req.local_path else workspace_intake.intake_public(workspace)
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@router.get("/api/v1/project-workspaces/{workspace_id}/diff", tags=["project-workspaces"])
async def diff_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        return {"status": "success", "diff": workspace_changes.workspace_diff(workspace)}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/api/v1/project-workspaces/{workspace_id}/patch", tags=["project-workspaces"])
async def patch_project_workspace(
    workspace_id: str, req: WorkspacePatchRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        return {"status": "success", "patch": workspace_changes.apply_patch(workspace, req.diff)}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/api/v1/project-workspaces/{workspace_id}/checks", tags=["project-workspaces"])
async def check_project_workspace(
    workspace_id: str, req: WorkspaceCheckRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        result = workspace_checks.run_check(
            workspace, req.profile, network=req.network, preview=req.preview,
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "check": result}


@router.post("/api/v1/project-workspaces/{workspace_id}/repair", tags=["project-workspaces"])
async def repair_project_workspace(
    workspace_id: str, req: WorkspaceChecksRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        result = workspace_repair.run_approved_checks(
            workspace, req.profiles, network=req.network,
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "repair": result}


@router.get("/api/v1/project-workspaces/{workspace_id}/activity", tags=["project-workspaces"])
async def project_workspace_activity(workspace_id: str, _: Guarded) -> dict[str, Any]:
    _project_workspace(workspace_id)
    return {"status": "success", "events": workspace_access.list_events(workspace_id)}


@router.post("/api/v1/project-workspaces/{workspace_id}/pause", tags=["project-workspaces"])
async def pause_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = workspace_lifecycle.pause(workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@router.post("/api/v1/project-workspaces/{workspace_id}/resume", tags=["project-workspaces"])
async def resume_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = workspace_lifecycle.resume(workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@router.post("/api/v1/project-workspaces/{workspace_id}/cancel", tags=["project-workspaces"])
async def cancel_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = workspace_lifecycle.cancel(workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@router.get("/api/v1/project-workspaces/{workspace_id}/cleanup", tags=["project-workspaces"])
async def preview_project_workspace_cleanup(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        return {"status": "success", "cleanup": workspace_lifecycle.cleanup_preview(workspace)}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/api/v1/project-workspaces/{workspace_id}/cleanup", tags=["project-workspaces"])
async def cleanup_project_workspace(
    workspace_id: str, req: WorkspaceCleanupRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        return {"status": "success", **workspace_lifecycle.cleanup(workspace, confirm=req.confirm)}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
