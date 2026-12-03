"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.agents.registry import registry as agent_registry
from app.api.deps import Guarded
from app.api.schemas import (
    ApprovalRequest,
)
from app.missions import store as mission_store
from app.missions.models import ApprovalDecision
from app.tools.registry import registry as tool_registry

log = logging.getLogger("jarvis")
catalog_router = APIRouter()

approvals_router = APIRouter()



# --------------------------------------------------------------------------
# Agents, tools, approvals
# --------------------------------------------------------------------------


@catalog_router.get("/api/v1/agents", tags=["agents"])
async def list_agents(_: Guarded) -> dict[str, Any]:
    agents = [a.describe() for a in agent_registry.all()]
    return {"status": "success", "count": len(agents), "agents": agents}


@catalog_router.get("/api/v1/tools", tags=["agents"])
async def list_tools(_: Guarded) -> dict[str, Any]:
    tools = tool_registry.describe()
    return {"status": "success", "count": len(tools), "tools": tools}


@approvals_router.get("/api/v1/approvals", tags=["agents"])
async def list_approvals(_: Guarded) -> dict[str, Any]:
    pending = mission_store.list_pending_approvals()
    return {"status": "success", "count": len(pending), "approvals": pending}


@approvals_router.post("/api/v1/approvals/{approval_id}", tags=["agents"])
async def decide_approval(approval_id: str, req: ApprovalRequest, _: Guarded) -> dict[str, Any]:
    """Approve or deny a parked dangerous action."""
    decision = ApprovalDecision.APPROVED if req.approve else ApprovalDecision.DENIED
    if not mission_store.decide_approval(approval_id, decision):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Unknown approval, or it was already decided."
        )
    return {"status": "success", "approval_id": approval_id, "decision": decision.value}
