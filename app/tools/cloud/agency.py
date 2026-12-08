"""Read-only agency studio tools."""

from __future__ import annotations

import json
from typing import Any

from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, ToolError, tool


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _agency_unavailable(reason: str) -> ToolError:
    return ToolError(f"agency data is unavailable: {reason}")


def _load_agency():
    try:
        import agency.store as agency_store  # noqa: WPS433
        from agency.scope import require_brand_id
    except ImportError as exc:
        raise _agency_unavailable("agency module could not be imported") from exc
    return agency_store, require_brand_id


@tool(
    name="agency.overview",
    description="Summarise one brand: metadata and client counts from the agency store.",
    parameters={
        "type": "object",
        "properties": {"brand_id": {"type": "string", "minLength": 1}},
        "required": ["brand_id"],
        "additionalProperties": False,
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def agency_overview(brand_id: str, **_: Any) -> str:
    try:
        agency_store, require_brand_id = _load_agency()
        brand_key = require_brand_id(brand_id)
        brand = agency_store.get_brand(brand_key)
        if brand is None:
            raise ToolError(f"unknown brand_id: {brand_key}")
        clients = agency_store.list_clients(brand_key, limit=200)
    except ToolError:
        raise
    except Exception as exc:
        raise _agency_unavailable(str(exc)) from exc
    return _json(
        {
            "brand": brand.to_dict(),
            "client_count": len(clients),
            "notes": "Projects, deliverables, and calendar are not queried in this scaffold tool.",
        }
    )


@tool(
    name="agency.clients",
    description="List clients for a brand from the agency studio store.",
    parameters={
        "type": "object",
        "properties": {
            "brand_id": {"type": "string", "minLength": 1},
            "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 50},
        },
        "required": ["brand_id"],
        "additionalProperties": False,
    },
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def agency_clients(brand_id: str, limit: int = 50, **_: Any) -> str:
    try:
        agency_store, require_brand_id = _load_agency()
        brand_key = require_brand_id(brand_id)
        rows = agency_store.list_clients(brand_key, limit=limit)
    except ToolError:
        raise
    except Exception as exc:
        raise _agency_unavailable(str(exc)) from exc
    return _json({"clients": [row.to_dict() for row in rows]})