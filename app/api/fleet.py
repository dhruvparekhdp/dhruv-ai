"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.api.deps import Guarded
from app.api.schemas import (
    EnrolmentRequest,
    NodeDispatchRequest,
    NodeTrustRequest,
)
from app.nodes import store as node_store
from app.nodes.gateway import NoNodeAvailable, gateway
from app.tools.registry import registry as tool_registry

log = logging.getLogger("jarvis")
router = APIRouter()



@router.get("/api/v1/nodes", tags=["fleet"])
async def list_nodes(_: Guarded) -> dict[str, Any]:
    """Every enrolled node and what it can do."""
    nodes = node_store.list_nodes()
    connected = set(gateway.connected_ids())
    payload = []
    for node in nodes:
        item = node.describe()
        item["connected"] = node.node_id in connected
        payload.append(item)
    return {
        "status": "success",
        "count": len(payload),
        "online": sum(1 for n in payload if n["connected"]),
        "nodes": payload,
    }


@router.post("/api/v1/nodes/enrol", tags=["fleet"], status_code=status.HTTP_201_CREATED)
async def create_enrolment(req: EnrolmentRequest, _: Guarded) -> dict[str, Any]:
    """Mint a one-time join token. Shown once, expires in 30 minutes."""
    token = node_store.create_enrolment_token(req.label)
    return {
        "status": "success",
        "enrolment_token": token,
        "expires_in_minutes": node_store.ENROLMENT_TTL_MINUTES,
        "note": "Shown once. Give it to the node agent on first start.",
    }


@router.post("/api/v1/nodes/{node_id}/trust", tags=["fleet"])
async def set_node_trust(node_id: str, req: NodeTrustRequest, _: Guarded) -> dict[str, Any]:
    """Designate which node may run untrusted, model-generated code.

    Deliberately explicit: a node never becomes the sandbox by accident.
    """
    if not node_store.set_untrusted_ok(node_id, req.untrusted_ok):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown node_id.")
    return {"status": "success", "node_id": node_id, "untrusted_ok": req.untrusted_ok}


@router.post("/api/v1/nodes/dispatch", tags=["fleet"])
async def dispatch_to_node(req: NodeDispatchRequest, _: Guarded) -> dict[str, Any]:
    """Run a node tool directly, as the user.

    This is what the Files and System panels call, and it is the fastest way to
    check a node is actually working.

    No approval gate here, deliberately: the gate exists to hold *agents*
    accountable to the human, and the human is the one making this call. The
    node still enforces its own path jail and shell allowlist, so "direct" does
    not mean "unbounded".
    """
    tool = tool_registry.get(req.tool)
    if tool is None or not tool.requires_node:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"'{req.tool}' is not a node tool. Node tools: "
            + ", ".join(t["name"] for t in tool_registry.describe() if t["requires_node"]),
        )

    try:
        outcome = await gateway.dispatch(
            tool=tool.name,
            arguments=req.arguments,
            capability=tool.node_capability,
            untrusted=tool.untrusted,
            node_id=req.node_id,
            timeout=req.timeout,
        )
    except NoNodeAvailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    return {"status": "success", "tool": tool.name, **outcome}


@router.delete("/api/v1/nodes/{node_id}", tags=["fleet"])
async def revoke_node(node_id: str, _: Guarded) -> dict[str, Any]:
    """Remove a node. Its secret stops working immediately."""
    if not node_store.revoke(node_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown node_id.")
    await gateway.detach(node_id)
    return {"status": "success", "node_id": node_id}
