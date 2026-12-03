"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter

from app.alerts import store as alert_store
from app.api.deps import Guarded

log = logging.getLogger("jarvis")
router = APIRouter()



@router.get("/api/v1/briefing", tags=["alerts"])
async def latest_briefing(_: Guarded) -> dict[str, Any]:
    """Delivery status for the latest daily briefing. The text stays on the mission."""
    from app.alerts import briefing as briefing_job

    return {"status": "success", "delivery": briefing_job.latest()}


@router.get("/api/v1/alerts", tags=["alerts"])
async def list_alerts(_: Guarded) -> dict[str, Any]:
    """Delivered in-app alerts. Quiet-hours rows are stored and not listed."""
    alerts = alert_store.inbox()
    return {"status": "success", "count": len(alerts), "alerts": alerts}
