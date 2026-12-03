"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import Guarded
from app.api.schemas import (
    DeviceCheckinRequest,
)
from app.core.timefmt import present_times
from app.devices import store as device_store
from app.devices.store import DeviceError
from app.services.websocket_manager import ws_manager

log = logging.getLogger("jarvis")
router = APIRouter()



# --------------------------------------------------------------------------
# Reporting devices (the iPhone — D-013)
# --------------------------------------------------------------------------


@router.post("/api/v1/devices/checkin", tags=["devices"], status_code=status.HTTP_201_CREATED)
async def device_checkin(req: DeviceCheckinRequest, _: Guarded) -> dict[str, Any]:
    """A phone reporting on itself. Every check-in is kept, never overwritten."""
    try:
        report = device_store.record(
            req.device_id, name=req.name, platform=req.platform, model=req.model,
            os_version=req.os_version, app_version=req.app_version, via=req.via,
            metrics=req.metrics,
        )
    except DeviceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    await ws_manager.broadcast("device", f"Check-in from {report['name'] or report['device_id']}")
    return {"status": "success", "report": present_times(report)}


@router.get("/api/v1/devices", tags=["devices"])
async def list_devices(_: Guarded) -> dict[str, Any]:
    devices = [present_times(row) for row in device_store.latest_per_device()]
    return {"status": "success", "count": len(devices), "devices": devices}


@router.get("/api/v1/devices/{device_id}/reports", tags=["devices"])
async def device_reports(
    device_id: str, _: Guarded, limit: int = Query(default=50, ge=1, le=500)
) -> dict[str, Any]:
    reports = [present_times(row) for row in device_store.history(device_id, limit=limit)]
    return {"status": "success", "count": len(reports), "reports": reports}


@router.delete("/api/v1/devices/{device_id}", tags=["devices"])
async def forget_device(device_id: str, _: Guarded) -> dict[str, Any]:
    """Wipe everything a device has reported."""
    removed = device_store.forget(device_id)
    if removed == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No reports from that device.")
    return {"status": "success", "device_id": device_id, "removed": removed}
