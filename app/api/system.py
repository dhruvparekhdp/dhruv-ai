"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

# Tests reload app.agent.orchestrator per case. A bound name would keep the old instance.
import app.agent.orchestrator as orchestrator_module
from app.api.constants import APP_VERSION
from app.core import provider_secrets
from app.core.config import get_settings
from app.core.db import ping_database, ping_memory_database
from app.core.telemetry import telemetry
from app.missions.scheduler import scheduler
from app.todos import reminders as todo_reminders

log = logging.getLogger("jarvis")
router = APIRouter()


# --------------------------------------------------------------------------
# Health & metadata
# --------------------------------------------------------------------------


@router.get("/health", tags=["system"])
async def health() -> dict[str, Any]:
    """Liveness plus an honest report of how the service is actually running."""
    settings = get_settings()
    payload: dict[str, Any] = {
        "status": "ok",
        "service": "jarvis-host-engine",
        "version": APP_VERSION,
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "storage": settings.storage_backend,
        "storage_durable": settings.storage_backend == "postgres",
        "memory_storage": (
            "postgres" if settings.memory_database_url.startswith("postgres") else settings.storage_backend
        ),
        "memory_storage_durable": (
            settings.memory_database_url.startswith("postgres") or settings.storage_backend == "postgres"
        ),
        "auth_enabled": settings.auth_enabled,
        "engines": orchestrator_module.orchestrator.engines.describe(),
    }
    try:
        payload["telemetry"] = telemetry.stats()
    except Exception as exc:
        log.exception("health telemetry failed")
        payload["status"] = "degraded"
        # str(exc) can be a DSN or a driver message. The probe only needs to
        # know that the counters could not be read.
        payload["telemetry_error"] = type(exc).__name__ if settings.debug else "unavailable"
    return payload


@router.get("/ready", tags=["system"])
async def ready() -> JSONResponse:
    """Readiness: database, scheduler, and which integrations are configured.

    Unauthenticated, like /health, so a probe can call it. Optional
    integrations that are not configured do not fail readiness: Jarvis is
    meant to boot on the local engine with no keys. A database the process
    cannot read does fail it. The body never includes a URL or a secret,
    only configured / unconfigured.
    """
    database_ok = ping_database()
    memory_database_ok = ping_memory_database()
    scheduler_ok = hasattr(scheduler, "_running")
    settings = get_settings()
    integrations = {
        "echo": "configured",
        "groq": "configured" if settings.groq_enabled else "unconfigured",
        "gemini": "configured" if settings.gemini_enabled else "unconfigured",
        "search": "configured" if settings.search_api_key else "unconfigured",
        "telegram": "configured" if todo_reminders.configured() else "unconfigured",
    }
    provider_keys = provider_secrets.key_state()
    ok = database_ok and memory_database_ok and scheduler_ok
    return JSONResponse(
        status_code=200 if ok else 503,
        content={
            "status": "ready" if ok else "not_ready",
            "checks": {
                "database": "ok" if database_ok else "error",
                "memory_database": "ok" if memory_database_ok else "error",
                "scheduler": "ok" if scheduler_ok else "error",
                "integrations": integrations,
                "provider_keys": provider_keys,
            },
        },
    )
