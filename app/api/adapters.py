"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter

from app.adapters.registry import registry as adapter_registry
from app.api.deps import Guarded

log = logging.getLogger("jarvis")
router = APIRouter()



@router.get("/api/v1/adapters/health", tags=["adapters"])
async def adapters_health(_: Guarded) -> dict[str, Any]:
    """Circuit and last result for every registered adapter.

    This does not call the upstreams. Probing on every read would open
    circuits and spend rate limit on the observation itself.
    """
    report = adapter_registry.health()
    return {"status": "success", **report}
