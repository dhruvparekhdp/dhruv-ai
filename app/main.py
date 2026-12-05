"""Jarvis host engine -- FastAPI gateway.

Serves both the JSON API and the PWA from a single origin, which is what makes
a sub-30-minute cloud deploy possible: one service, one HTTPS certificate, no
CORS negotiation, and an iPhone-installable app at the root URL.

The API contract here is frozen -- the Phase 2 Ionic + Angular dashboard is
built against exactly these routes, so the vanilla PWA in app/static can be
replaced without touching the backend.
"""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import secrets
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import parse_qs

from agency.migrate import migrate_up
from agency.router import router as agency_router
from agency.seed import seed_if_empty
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.adapters.registry import registry as adapter_registry
from app.agent import prompts
from app.agent.orchestrator import orchestrator
from app.agents.registry import registry as agent_registry
from app.alerts import store as alert_store
from app.brain.routes import router as brain_router
from app.channels import telegram as telegram_channel
from app.core import auth_store, provider_secrets
from app.core import usage as usage_ledger
from app.core.config import get_settings
from app.core.correlation import CorrelationMiddleware
from app.core.db import ping_database, ping_memory_database
from app.core.http_guard import (
    RequestGuardMiddleware,
    SecurityHeadersMiddleware,
    client_failure_detail,
    cors_middleware_config,
    enforce_rate_limit,
    server_error_response,
)
from app.core.security import (
    TOKEN_HEADER,
    AuthGateMiddleware,
    StartupRefused,
    attempt_login,
    auth_error,
    authorize,
    enforce_startup_policy,
    is_loopback,
    issue_token,
    presented_token,
    require_passcode,
    reset_auth_state,
    revoke_token,
)
from app.core.structured_log import configure_logging
from app.core.telemetry import telemetry
from app.devices import store as device_store
from app.devices.store import DeviceError
from app.fleet.kill import FleetHaltedError, assert_dispatch_allowed
from app.gaps import store as gap_store
from app.gaps.store import GapError
from app.imports.routes import router as import_router
from app.memory import search as memory_search
from app.memory import store as memory_store
from app.missions import store as mission_store
from app.missions.models import ApprovalDecision, Budget
from app.missions.scheduler import scheduler
from app.nodes import store as node_store
from app.nodes.gateway import NoNodeAvailable, gateway
from app.nodes.models import NodeStatus, parse_capabilities
from app.schedule import jobs as schedule_jobs
from app.schedule import runner as schedule_runner
from app.schedule import store as schedule_store
from app.services.websocket_manager import ws_manager
from app.todos import reminders as todo_reminders
from app.todos import seed as todo_seed
from app.todos import store as todo_store
from app.todos.models import TodoError
from app.tools import cloud as _cloud_tools  # noqa: F401 - import registers the tools
from app.tools import node as _node_tools  # noqa: F401 - import registers the tools
from app.tools.registry import registry as tool_registry
from app.watchers import store as watcher_store
from app.work_tasks import store as work_task_store
from app.work_tasks.models import TaskError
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

configure_logging()
log = logging.getLogger("jarvis")

STATIC_DIR = Path(__file__).parent / "static"
_LOCAL_SETUP_TOKENS: dict[str, tuple[str, float]] = {}
_LOCAL_SETUP_LOCK = threading.Lock()
_LOCAL_SETUP_TTL_SECONDS = 15 * 60


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    # Before any socket accepts work and before the database is opened. A
    # missing passcode or an accidental public bind must not serve a single
    # request, including /health.
    try:
        bind_host = enforce_startup_policy(settings)
    except StartupRefused as exc:
        # Expected policy failure, not a bug. Log the reason without a traceback
        # so a journal full of stack frames does not hide the one line that matters.
        log.error("%s", exc)
        raise

    from app.agent.persona import load_persona

    load_persona()
    telemetry.init_db()
    provider_secrets.init_db()
    orchestrator.reload_provider_engines()
    auth_store.init_db()
    from app.brain import init_db as init_brain
    from app.imports import datasets as dataset_store

    init_brain()
    usage_ledger.init_db()
    mission_store.init_db()
    memory_store.init_db()
    dataset_store.init_db()
    node_store.init_db()
    todo_store.init_db()
    device_store.init_db()
    gap_store.init_db()
    telegram_channel.init_db()
    schedule_store.init_db()
    watcher_store.init_db()
    work_task_store.init_db()
    workspace_store.init_db()
    workspace_access.init_db()
    alert_store.init_db()
    from app.alerts import briefing as briefing_job

    briefing_job.init_db()

    # Only writes on a genuinely empty table, so a restart neither duplicates
    # the backlog nor resurrects finished work.
    seeded = todo_seed.seed_if_empty()
    if seeded:
        log.info("Seeded %d starting todos.", seeded)

    # Agency tables are versioned separately from the orchestrator schema.
    # seed_if_empty also migrates, but the applied list is logged here so a
    # boot that changed the schema says so.
    applied = migrate_up()
    if applied:
        log.info("agency migrations applied: %s", ", ".join(applied))
    seeded_brands = seed_if_empty()
    if seeded_brands:
        log.info("Seeded %d agency brands.", seeded_brands)

    # Tools are registered by the import above; agent definitions are validated
    # against them here, so a bad definition fails loudly at boot rather than
    # halfway through a mission.
    agent_registry.load()

    # Nothing is connected until it re-announces itself; otherwise the fleet
    # view would show pre-crash state and dispatch into dead sockets.
    was_online = node_store.mark_all_offline()
    if was_online:
        log.info("marked %d node(s) offline pending reconnect", was_online)

    # Recover anything a crash, restart, or redeploy left mid-flight before
    # accepting new work.
    recovered = mission_store.reconcile_orphaned_tasks()
    if recovered["tasks_requeued"] or recovered["missions_resumed"]:
        log.warning(
            "recovered from unclean shutdown: %d task(s) requeued, %d mission(s) resumed",
            recovered["tasks_requeued"], recovered["missions_resumed"],
        )

    log.info(
        "Jarvis up | storage=%s | engines=%s | auth=%s | bind=%s | agents=%s | tools=%d",
        settings.storage_backend,
        ",".join(orchestrator.engines.available()),
        "on" if settings.auth_enabled else "OFF",
        bind_host,
        ",".join(agent_registry.ids()),
        len(tool_registry.names()),
    )
    if orchestrator.engines.is_degraded:
        log.warning("No GROQ_API_KEY or GEMINI_API_KEY set - running on local echo engine.")
    if not settings.auth_enabled:
        log.warning("No JARVIS_PASSCODE set - the API is unauthenticated.")
    if settings.cors_wildcard_ignored:
        # A star combined with credentials would reflect any Origin and send
        # cookies. Dropping it is the whole point of the allowlist.
        log.warning(
            "JARVIS_CORS_ORIGINS contains '*', which is ignored. "
            "List explicit origins; credentials are never paired with a wildcard."
        )
    if settings.storage_backend == "sqlite":
        # The default on the host (D-027). Only a problem on a host whose disk
        # does not survive a restart.
        log.info("Using SQLite at %s.", settings.sqlite_path)

    purged = memory_store.purge_expired()
    if purged:
        log.info("purged %d expired memory entry(ies)", purged)

    # Inbound Telegram. Off unless a token and the owner's chat ID are both set,
    # and switchable off with JARVIS_TELEGRAM_POLL=0 — e.g. on a dev laptop
    # while the host is polling the same bot (D-029: one poller per token).
    telegram_task: asyncio.Task | None = None
    channel: telegram_channel.TelegramChannel | None = None
    poll_enabled = os.getenv("JARVIS_TELEGRAM_POLL", "1").strip().lower() not in {"0", "false", "no", "off"}
    if telegram_channel.configured() and poll_enabled:
        channel = telegram_channel.TelegramChannel()
        telegram_task = asyncio.create_task(channel.run(), name="telegram-channel")
    elif telegram_channel.configured():
        log.info("Telegram inbound disabled by JARVIS_TELEGRAM_POLL.")

    schedule_task: asyncio.Task | None = None
    schedule_enabled = os.getenv("JARVIS_SCHEDULE", "1").strip().lower() not in {"0", "false", "no", "off"}
    if schedule_enabled:
        schedule_runner.register("reminders", schedule_jobs.run_reminders)
        schedule_runner.register("watchers", schedule_jobs.run_watcher_job)
        schedule_runner.register("alerts", schedule_jobs.run_alert_evaluation)
        schedule_runner.register("consolidate", schedule_jobs.run_consolidation)
        schedule_runner.register("briefing", schedule_jobs.run_daily_briefing)
        schedule_task = asyncio.create_task(schedule_runner.run_loop(), name="schedule-loop")
    else:
        log.info("Background schedule disabled by JARVIS_SCHEDULE.")

    try:
        yield
    finally:
        if schedule_task:
            schedule_runner.stop()
            schedule_task.cancel()
            try:
                await schedule_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001 - shutting down
                pass
        if channel and telegram_task:
            channel.stop()
            telegram_task.cancel()
            try:
                await telegram_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001 - shutting down
                pass


app = FastAPI(
    title="Jarvis Host Engine",
    version="0.1.0",
    description="Phase 1: conversation, mood check-ins, and dataset-grade telemetry.",
    lifespan=lifespan,
)

# Innermost first. CORS is outermost so a 413 or 500 still carries the
# allowlist headers for an origin that was actually named. Security headers
# sit outside the body guard so those refusals get the browser policy too.
# The PWA is same-origin and needs no CORS entry. JARVIS_CORS_ORIGINS is for
# a second origin, such as the Ionic dev server on :8100.
app.add_middleware(RequestGuardMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(AuthGateMiddleware)
app.add_middleware(CORSMiddleware, **cors_middleware_config())
# Correlation is the outermost wrapper, so every response carries the id.
app.add_middleware(CorrelationMiddleware)

# Own prefix and own tables. The passcode dependency sits on the router
# itself: this path is not under /api/v1, where the rest of the gate lives,
# and leaving it open would expose client records on a reachable host.
app.include_router(agency_router, prefix="/api/agency")
app.include_router(brain_router, prefix="/api/v1")
app.include_router(import_router, prefix="/api/v1")

Guarded = Annotated[None, Depends(require_passcode)]


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception) -> Any:
    """Last resort. The client never sees a traceback or a settings value.

    HTTPException and validation errors have their own handlers, which Starlette
    picks first by walking the exception's class hierarchy. This one is for
    everything that escaped a route. JARVIS_DEBUG may attach the trace; the
    default body is a fixed sentence.
    """
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return server_error_response(exc)


# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------


class LoginRequest(BaseModel):
    # Absent is an attempt, not a validation error: the client must see 401,
    # and the lockout must count it. Capped so a huge body cannot stall sha256.
    passcode: str = Field(default="", max_length=500)


class PasscodeChangeRequest(BaseModel):
    # A long numeric passcode is supported; require enough length for a
    # public endpoint rather than accepting a short PIN such as 112233.
    new_passcode: str = Field(min_length=20, max_length=500)


class ProviderKeyRequest(BaseModel):
    provider: str = Field(pattern="^[a-z0-9][a-z0-9_-]{0,39}$")
    api_key: str = Field(min_length=1, max_length=4096)
    name: str = Field(default="", max_length=80)
    endpoint: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=160)
    protocol: str = Field(default="openai", pattern="^(openai|gemini|anthropic|huggingface|kaggle|custom)$")


class ProviderToggleRequest(BaseModel):
    provider: str = Field(pattern="^[a-z0-9][a-z0-9_-]{0,39}$")
    enabled: bool


class ProviderRequest(BaseModel):
    provider: str = Field(pattern="^[a-z0-9][a-z0-9_-]{0,39}$")


class SessionStartRequest(BaseModel):
    client_type: str = Field(default="WEB_PWA", max_length=32)
    user_agent: str = Field(default="", max_length=500)
    title: str = Field(default="", max_length=120)
    group_name: str = Field(default="", max_length=64)


class SessionUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    group_name: str | None = Field(default=None, max_length=64)


class CommandRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    prompt: str = Field(min_length=1, max_length=8000)
    intent_override: str | None = Field(default=None, max_length=32)
    # Omitted means the existing fast path. research and local are opt-in.
    mode: str = Field(default="fast", pattern="^(fast|research|local)$")


class MoodRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    score: int = Field(ge=prompts.MIN_MOOD, le=prompts.MAX_MOOD)
    note: str = Field(default="", max_length=2000)


class FeedbackRequest(BaseModel):
    trajectory_id: str = Field(min_length=1, max_length=100)
    rating: int = Field(ge=-1, le=1)
    reason: str = Field(default="", max_length=32)


class MissionRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=8000)
    session_id: str = Field(default="", max_length=100)
    budget: dict[str, int] | None = None
    #: Optionally block for up to N seconds so simple missions can be awaited
    #: inline instead of polling.
    wait_seconds: float = Field(default=0, ge=0, le=120)


class ApprovalRequest(BaseModel):
    approve: bool


class MemoryWriteRequest(BaseModel):
    scope: str = Field(default="user", max_length=16)
    key: str = Field(min_length=1, max_length=200)
    value: str = Field(min_length=1, max_length=4000)
    source_ref: str = Field(default="", max_length=128)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    sensitivity: str = Field(default="normal", max_length=16)
    expires_at: str | None = Field(default=None, max_length=40)


class MemoryUpdateRequest(BaseModel):
    value: str = Field(min_length=1, max_length=4000)


class TodoCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    track: str = Field(min_length=1, max_length=32)
    priority: int = Field(default=2, ge=1, le=3)
    status: str = Field(default="inbox", max_length=16)
    notes: str = Field(default="", max_length=4000)
    due_at: str | None = None
    remind_at: str | None = None
    # Defaults to the human. An agent filing work must say so, so a backlog of
    # unasked-for suggestions stays visible as exactly that.
    source: str = Field(default="me", max_length=16)


class TodoUpdateRequest(BaseModel):
    """Every field optional — `exclude_unset` is what makes this a real PATCH.

    Without it, omitting a field would send None and blank it, so clearing a
    due date and not mentioning one would be indistinguishable.
    """

    title: str | None = Field(default=None, min_length=1, max_length=300)
    track: str | None = Field(default=None, max_length=32)
    status: str | None = Field(default=None, max_length=16)
    priority: int | None = Field(default=None, ge=1, le=3)
    notes: str | None = Field(default=None, max_length=4000)
    due_at: str | None = None
    remind_at: str | None = None


class DeviceCheckinRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=100)
    name: str = Field(default="", max_length=100)
    platform: str = Field(default="", max_length=32)
    model: str = Field(default="", max_length=64)
    os_version: str = Field(default="", max_length=32)
    app_version: str = Field(default="", max_length=32)
    #: What produced this report: "app_open", "siri", "shortcut:arrived_office".
    via: str = Field(default="", max_length=64)
    metrics: dict[str, Any] = Field(default_factory=dict)


class TrackActiveRequest(BaseModel):
    is_active: bool
    note: str = Field(default="", max_length=500)


class WorkTaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    notes: str = Field(default="", max_length=4000)
    due_at: str | None = None
    priority: int = Field(default=2, ge=1, le=3)
    tags: list[str] = Field(default_factory=list)
    recurrence: str = Field(default="none", max_length=16)
    link_kind: str | None = None
    link_id: str | None = None


class WorkTaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    notes: str | None = Field(default=None, max_length=4000)
    due_at: str | None = None
    priority: int | None = Field(default=None, ge=1, le=3)
    tags: list[str] | None = None
    recurrence: str | None = Field(default=None, max_length=16)
    link_kind: str | None = None
    link_id: str | None = None


class EnrolmentRequest(BaseModel):
    label: str = Field(default="", max_length=100)


class NodeTrustRequest(BaseModel):
    untrusted_ok: bool


class NodeDispatchRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)
    node_id: str | None = Field(default=None, max_length=100)
    timeout: float = Field(default=60, ge=1, le=300)


class ProjectWorkspaceRequest(BaseModel):
    mission_id: str = Field(min_length=1, max_length=100)
    task_id: str = Field(min_length=1, max_length=100)
    source_url: str = Field(default="", max_length=2048)
    source_repo_id: str = Field(default="", max_length=200)


class WorkspaceGrantRequest(BaseModel):
    category: str = Field(min_length=1, max_length=40)
    ttl_seconds: int = Field(default=3600, ge=60, le=86400)


class WorkspaceIntakeRequest(BaseModel):
    local_path: str = Field(default="", max_length=2048)


class WorkspacePatchRequest(BaseModel):
    diff: str = Field(min_length=1, max_length=200_000)


class WorkspaceCheckRequest(BaseModel):
    profile: str = Field(min_length=1, max_length=40)
    network: bool = False
    preview: bool = False


class WorkspaceChecksRequest(BaseModel):
    profiles: list[str] = Field(min_length=1, max_length=8)
    network: bool = False


class WorkspaceCleanupRequest(BaseModel):
    confirm: bool = False


# --------------------------------------------------------------------------
# Health & metadata
# --------------------------------------------------------------------------


def _build_sha() -> str:
    """Return the deployed commit SHA from env or git HEAD, never raising."""
    for key in ("JARVIS_BUILD_SHA", "GITHUB_SHA"):
        val = os.getenv(key, "").strip()
        if val:
            return val[:40]
    head_file = Path(__file__).resolve().parent.parent / ".git" / "HEAD"
    if head_file.is_file():
        head = head_file.read_text(encoding="utf-8", errors="ignore").strip()
        if head.startswith("ref: "):
            ref_path = head_file.parent / head[5:].strip()
            if ref_path.is_file():
                return ref_path.read_text(encoding="utf-8", errors="ignore").strip()[:40]
        elif head:
            return head[:40]
    return "unknown"


@app.get("/health", tags=["system"])
async def health() -> dict[str, Any]:
    """Liveness plus an honest report of how the service is actually running."""
    settings = get_settings()
    payload: dict[str, Any] = {
        "status": "ok",
        "service": "jarvis-host-engine",
        "version": app.version,
        "git_sha": _build_sha(),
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
        "engines": orchestrator.engines.describe(),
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


@app.get("/ready", tags=["system"])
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
            "git_sha": _build_sha(),
            "checks": {
                "database": "ok" if database_ok else "error",
                "memory_database": "ok" if memory_database_ok else "error",
                "scheduler": "ok" if scheduler_ok else "error",
                "integrations": integrations,
                "provider_keys": provider_keys,
            },
        },
    )
def _token_payload(token: str, expires_at: float) -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "success",
        "token_type": "bearer",
        "token": token,
        "expires_at": datetime.fromtimestamp(expires_at, UTC).isoformat(timespec="seconds"),
        "expires_in": settings.session_ttl_seconds,
    }


@app.post("/api/v1/auth/login", tags=["auth"])
async def login(req: LoginRequest) -> dict[str, Any]:
    """Exchange the passcode for an expiring session token.

    Failures share the global lockout with the passcode header, so guessing
    on either door locks both. The token is the session; the passcode stays
    the credential and is not returned.
    """
    decision = attempt_login(req.passcode)
    if decision != "ok":
        raise auth_error(decision)
    token, expires_at = issue_token()
    return _token_payload(token, expires_at)


@app.post("/api/v1/auth/logout", tags=["auth"])
async def logout(
    _: Guarded,
    x_jarvis_token: str | None = Header(default=None, alias=TOKEN_HEADER),
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    """Revoke the presented session token. A passcode-only call has nothing to revoke."""
    revoke_token(presented_token(x_jarvis_token, authorization))
    return {"status": "success"}


@app.post("/api/v1/auth/passcode", tags=["auth"])
async def change_passcode(req: PasscodeChangeRequest, _: Guarded) -> dict[str, str]:
    """Change the shared passcode after authenticating; persist only its verifier."""
    auth_store.set_passcode(req.new_passcode)
    # A passcode rotation invalidates every browser/API session immediately.
    reset_auth_state()
    return {"status": "success"}


@app.get("/api/v1/settings/providers", tags=["settings"])
async def provider_settings(_: Guarded) -> dict[str, Any]:
    return {"providers": provider_secrets.status()}


@app.post("/api/v1/settings/providers/reveal", tags=["settings"])
async def reveal_provider_key(req: ProviderRequest, _: Guarded) -> dict[str, str]:
    try:
        return {"api_key": provider_secrets.reveal(req.provider)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/settings/providers/test", tags=["settings"])
async def test_provider_key(req: ProviderKeyRequest, _: Guarded) -> dict[str, Any]:  # noqa: PT019
    """Check a credential against the provider without saving or logging it."""
    import httpx

    from app.core.netguard import NetGuardError
    from app.core.netguard import request as guarded_request

    if req.provider == "groq":
        url = "https://api.groq.com/openai/v1/models"
        headers = {"Authorization": f"Bearer {req.api_key.strip()}"}
    elif req.provider == "gemini":
        url = "https://generativelanguage.googleapis.com/v1beta/models"
        headers = {"x-goog-api-key": req.api_key.strip()}
    elif req.protocol == "openai" and req.endpoint:
        url = req.endpoint.rstrip("/") + "/models"
        headers = {"Authorization": f"Bearer {req.api_key.strip()}"}
    else:
        return {
            "ok": False,
            "message": (
                "Test is available for Groq, Gemini, and OpenAI-compatible endpoints. "
                "For this API format, check its provider console before saving."
            ),
        }
    try:
        response = await guarded_request("GET", url, headers=headers, timeout_seconds=15)
    except NetGuardError as exc:
        return {"ok": False, "message": str(exc)}
    except httpx.TimeoutException:
        return {"ok": False, "message": "Provider check timed out. Check the endpoint and try again."}
    except httpx.HTTPError:
        return {"ok": False, "message": "Could not reach the provider. Check the base URL and try again."}
    if response.is_success:
        return {"ok": True, "message": "Provider accepted the key."}
    if response.status_code in {401, 403}:
        return {
            "ok": False,
            "message": "Provider rejected this API key. Create or copy a valid key from that provider's API console.",
        }
    if response.status_code == 429:
        return {"ok": False, "message": "Provider rate-limited the check. Wait briefly and test again."}
    if response.status_code in {404, 405}:
        return {
            "ok": False,
            "message": "The endpoint did not expose a models check. Verify the base URL and API format.",
        }
    return {
        "ok": False,
        "message": (
            f"Provider check returned HTTP {response.status_code}. "
            "Verify the key and provider settings."
        ),
    }


@app.put("/api/v1/settings/providers", tags=["settings"])
async def save_provider_key(req: ProviderKeyRequest, _: Guarded) -> dict[str, Any]:
    try:
        provider_secrets.save(
            req.provider,
            req.api_key,
            name=req.name,
            endpoint=req.endpoint,
            model=req.model,
            protocol=req.protocol,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    orchestrator.reload_provider_engines()
    return {"providers": provider_secrets.status()}


@app.patch("/api/v1/settings/providers", tags=["settings"])
async def toggle_provider(req: ProviderToggleRequest, _: Guarded) -> dict[str, Any]:
    try:
        provider_secrets.set_enabled(req.provider, req.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    orchestrator.reload_provider_engines()
    return {"providers": provider_secrets.status()}


@app.delete("/api/v1/settings/providers/{provider}", tags=["settings"])
async def clear_provider_key(provider: str, _: Guarded) -> dict[str, Any]:
    try:
        provider_secrets.clear(provider)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    orchestrator.reload_provider_engines()
    return {"providers": provider_secrets.status()}


def _local_setup_page(token: str = "", message: str = "", *, done: bool = False) -> HTMLResponse:
    if done:
        content = (
            "<h1>Passcode saved</h1><p>Jarvis stored a salted verifier in its database. "
            "The passcode itself is not stored or shown. You can now sign in again using "
            "the new passcode.</p><p>This local recovery page remains available if testing requires another reset.</p>"
        )
    else:
        content = f"""
          <h1>Set or reset Jarvis passcode</h1>
          <p>Use at least 20 random characters. A long random numeric passcode is fine.</p>
          <p class="message" role="status">{message}</p>
          <form method="post" action="/local/passcode" autocomplete="off">
            <input type="hidden" name="setup_token" value="{token}">
            <label>New passcode<input type="password" name="passcode" minlength="20"
              maxlength="500" required autocomplete="new-password"></label>
            <label>Confirm passcode<input type="password" name="confirm" minlength="20"
              maxlength="500" required autocomplete="new-password"></label>
            <button type="submit">Save passcode</button>
          </form>
          <p class="note">This one-time page works only through a local SSH tunnel.
            It is not a public reset page.</p>
        """
    html = f"""<!doctype html><html lang="en"><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1"><title>Jarvis passcode setup</title>
      <style>
        body {{ margin:0; background:#090d16; color:#eef3ff; font:16px system-ui;
          display:grid; min-height:100vh; place-items:center }}
        main {{ width:min(440px,calc(100% - 40px)); padding:28px; border:1px solid #26324a;
          border-radius:18px; background:#111a2a; box-sizing:border-box }}
        h1 {{ margin-top:0 }} p {{ color:#b4c2da; line-height:1.5 }}
        label {{ display:block; margin:18px 0; color:#dce5f4 }}
        input {{ display:block; width:100%; box-sizing:border-box; margin-top:8px; padding:12px;
          border-radius:10px; border:1px solid #425273; background:#0b1220; color:white; font-size:16px }}
        button {{ width:100%; padding:13px; border:0; border-radius:10px; background:#4f8cff;
          color:white; font-size:16px; font-weight:700 }}
        .message {{ color:#ffd37a }} .note {{ font-size:13px }}
      </style>
      <main>{content}</main></html>"""
    return HTMLResponse(
        html,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        },
    )


def _local_reset_requested() -> bool:
    return os.getenv("JARVIS_LOCAL_RESET", "").strip().lower() in {"1", "true", "yes", "on"}


def _local_setup_client(request: Request) -> bool:
    """The first-passcode page is a local console, never a proxied route.

    A reverse proxy can present 127.0.0.1 as the peer while the real client is
    elsewhere. Forwarded headers are therefore a refusal, and the configured
    bind address is not a substitute for a loopback peer. Once a passcode
    exists, the page stays closed unless the owner set JARVIS_LOCAL_RESET.
    """
    if (
        request.headers.get("x-forwarded-for")
        or request.headers.get("forwarded")
        or request.headers.get("x-real-ip")
    ):
        return False
    client = request.client
    if client is None or not is_loopback(client.host):
        return False
    if _local_reset_requested():
        return True
    return not (os.getenv("JARVIS_PASSCODE", "").strip() or auth_store.has_stored_passcode())


def _new_local_setup_token(host: str) -> str:
    now = time.monotonic()
    token = secrets.token_urlsafe(32)
    with _LOCAL_SETUP_LOCK:
        for old, (_, expires) in list(_LOCAL_SETUP_TOKENS.items()):
            if expires <= now:
                _LOCAL_SETUP_TOKENS.pop(old, None)
        _LOCAL_SETUP_TOKENS[token] = (host, now + _LOCAL_SETUP_TTL_SECONDS)
    return token


def _consume_local_setup_token(token: str, host: str) -> bool:
    now = time.monotonic()
    with _LOCAL_SETUP_LOCK:
        saved = _LOCAL_SETUP_TOKENS.pop(token, None)
    return bool(saved and saved[0] == host and saved[1] > now)


@app.get("/local/passcode", response_class=HTMLResponse, include_in_schema=False)
async def local_passcode_setup_page(request: Request) -> HTMLResponse:
    """One-time first-passcode setup reachable only from the server itself."""
    if not _local_setup_client(request):
        raise HTTPException(status_code=404, detail="Not found")
    token = _new_local_setup_token(request.client.host if request.client else "")
    return _local_setup_page(token)


@app.post("/local/passcode", response_class=HTMLResponse, include_in_schema=False)
async def local_passcode_setup_submit(request: Request) -> HTMLResponse:
    """Save a single initial passcode from a local-only setup form."""
    if not _local_setup_client(request):
        raise HTTPException(status_code=404, detail="Not found")
    host = request.client.host if request.client else ""
    fields = parse_qs((await request.body()).decode("utf-8", errors="replace"), keep_blank_values=True)
    token = fields.get("setup_token", [""])[0]
    passcode = fields.get("passcode", [""])[0]
    confirmation = fields.get("confirm", [""])[0]
    if not _consume_local_setup_token(token, host):
        return HTMLResponse("Setup page expired. Reload it and try again.", status_code=403)
    if len(passcode) < 20 or len(passcode) > 500:
        return _local_setup_page(_new_local_setup_token(host), "Use at least 20 characters.")
    if not hmac.compare_digest(passcode, confirmation):
        return _local_setup_page(_new_local_setup_token(host), "The passcodes don't match.")
    auth_store.set_passcode(passcode)
    reset_auth_state()
    return _local_setup_page(done=True)


@app.get("/api/v1/greeting", tags=["chat"])
async def greeting(_: Guarded) -> dict[str, Any]:
    """Time-aware greeting and the mood scale, so the client has no hardcoded copy."""
    return {
        "greeting": prompts.greeting_for(),
        "mood_scale": [
            {"score": score, "label": label, "emoji": emoji}
            for score, (label, emoji) in sorted(prompts.MOOD_SCALE.items())
        ],
        "degraded": orchestrator.engines.is_degraded,
    }


# --------------------------------------------------------------------------
# Core API
# --------------------------------------------------------------------------


@app.post("/api/v1/session/start", tags=["chat"], status_code=status.HTTP_201_CREATED)
async def start_session(req: SessionStartRequest, _: Guarded) -> dict[str, Any]:
    session_id = telemetry.start_session(
        client_type=req.client_type,
        user_agent=req.user_agent,
        title=req.title,
        group_name=req.group_name,
    )
    await ws_manager.broadcast("session", f"Session started: {session_id}", session_id=session_id)
    return {"status": "success", "session_id": session_id}


@app.get("/api/v1/sessions", tags=["chat"])
async def list_sessions(
    _: Guarded,
    group_name: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    sessions = telemetry.list_sessions(group_name=group_name, limit=limit, offset=offset)
    return {"status": "success", "sessions": sessions, "count": len(sessions)}


@app.get("/api/v1/session/{session_id}", tags=["chat"])
async def get_session(session_id: str, _: Guarded) -> dict[str, Any]:
    """Cheap existence check so the client can reuse a stored session across
    reloads without spending an LLM call to find out whether it still exists."""
    return {"status": "success", "session_id": session_id, "exists": telemetry.session_exists(session_id)}


@app.patch("/api/v1/session/{session_id}", tags=["chat"])
async def update_session(session_id: str, req: SessionUpdateRequest, _: Guarded) -> dict[str, Any]:
    if req.title is not None and not req.title.strip():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "title must not be empty or whitespace.",
        )
    updated = telemetry.update_session(
        session_id,
        title=req.title,
        group_name=req.group_name,
    )
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id.")
    return {"status": "success", "session": updated}


@app.get("/api/v1/session/{session_id}/messages", tags=["chat"])
async def get_session_messages(
    session_id: str,
    _: Guarded,
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    if not telemetry.session_exists(session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id.")
    messages = telemetry.list_turns(session_id, limit=limit)
    return {
        "status": "success",
        "session_id": session_id,
        "messages": messages,
        "count": len(messages),
    }


@app.post("/api/v1/command", tags=["chat"])
async def execute_command(req: CommandRequest, _: Guarded) -> dict[str, Any]:
    """Main turn endpoint: route, complete, log, return."""
    if not telemetry.session_exists(req.session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id. Start a session first.")

    # After the cheap existence check, before the model call. A missing
    # session must not burn the window.
    enforce_rate_limit("llm")
    try:
        turn = await orchestrator.run_turn(
            session_id=req.session_id,
            user_prompt=req.prompt,
            intent_override=req.intent_override,
            mode=req.mode,
        )
    except Exception as exc:
        log.exception("command failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, client_failure_detail("Engine failure", exc)
        ) from exc

    return {
        "status": "success",
        "trajectory_id": turn.trajectory_id,
        "intent": turn.intent,
        "response": turn.response,
        "provider": turn.provider,
        "model": turn.model,
        "latency_ms": turn.latency_ms,
        "degraded": turn.degraded,
        "mission_id": turn.mission_id,
        "persona_version": turn.persona_version,
        "route": turn.route,
        "escalations": turn.escalations,
        "truncated": turn.truncated,
        "memory_candidate_id": turn.memory_candidate_id,
        "mode": turn.mode,
        "stop_reason": turn.stop_reason,
    }


@app.post("/api/v1/mood", tags=["mood"])
async def mood_checkin(req: MoodRequest, _: Guarded) -> dict[str, Any]:
    """Record a mood check-in and reply to it."""
    if not telemetry.session_exists(req.session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown session_id. Start a session first.")

    enforce_rate_limit("llm")
    try:
        turn, checkin_id = await orchestrator.run_mood_checkin(
            session_id=req.session_id, score=req.score, note=req.note
        )
    except Exception as exc:
        log.exception("mood check-in failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, client_failure_detail("Engine failure", exc)
        ) from exc

    return {
        "status": "success",
        "checkin_id": checkin_id,
        "trajectory_id": turn.trajectory_id,
        "score": req.score,
        "label": prompts.mood_label(req.score),
        "emoji": prompts.mood_emoji(req.score),
        "response": turn.response,
        "provider": turn.provider,
        "latency_ms": turn.latency_ms,
        "degraded": turn.degraded,
    }


@app.get("/api/v1/mood/history", tags=["mood"])
async def mood_history(
    _: Guarded, limit: int = Query(default=30, ge=1, le=365)
) -> dict[str, Any]:
    entries = telemetry.mood_history(limit=limit)
    scores = [e["mood_score"] for e in entries]
    return {
        "status": "success",
        "count": len(entries),
        "average": round(sum(scores) / len(scores), 2) if scores else None,
        "entries": entries,
    }


@app.post("/api/v1/feedback", tags=["telemetry"])
async def record_feedback(req: FeedbackRequest, _: Guarded) -> dict[str, Any]:
    """Attach a reward signal to a turn -- the preference data for later tuning."""
    try:
        stored = telemetry.record_feedback(req.trajectory_id, req.rating, reason=req.reason)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if not stored:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown trajectory_id.")
    await ws_manager.broadcast(
        "feedback",
        f"Reward {req.rating:+d} recorded for {req.trajectory_id}",
        trajectory_id=req.trajectory_id,
        rating=req.rating,
    )
    return {
        "status": "success",
        "trajectory_id": req.trajectory_id,
        "rating": req.rating,
        "reason": req.reason.strip().lower(),
    }


# --------------------------------------------------------------------------
# Missions
# --------------------------------------------------------------------------


def _task_payload(task: Any) -> dict[str, Any]:
    return {
        "task_id": task.task_id,
        "agent_id": task.agent_id,
        "correlation_id": task.correlation_id,
        "objective": task.objective,
        "status": task.status.value,
        "depends_on": task.depends_on,
        "result": task.result,
        "error": task.error,
        "attempts": task.attempts,
        "tokens": task.total_tokens,
        "tool_calls": task.tool_calls,
        "created_at": task.created_at,
    }


def _mission_payload(mission: Any, tasks: list[Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mission_id": mission.mission_id,
        "correlation_id": mission.correlation_id,
        "goal": mission.goal,
        "status": mission.status.value,
        "summary": mission.summary,
        "error": mission.error,
        "budget": mission.budget.as_dict(),
        "created_at": mission.created_at,
        "updated_at": mission.updated_at,
    }
    if tasks is not None:
        done = sum(1 for t in tasks if t.is_terminal)
        payload["tasks"] = [_task_payload(t) for t in tasks]
        payload["progress"] = {
            "total": len(tasks),
            "done": done,
            "percent": round(100 * done / len(tasks)) if tasks else 0,
        }
    return payload


@app.post("/api/v1/missions", tags=["missions"], status_code=status.HTTP_201_CREATED)
async def create_mission(req: MissionRequest, _: Guarded) -> dict[str, Any]:
    """Create a mission and start it in the background."""
    # The planner and the agents are the expensive part. Refuse before
    # create_mission so a flood never opens a mission row.
    enforce_rate_limit("mission")
    mission = await scheduler.create_mission(
        goal=req.goal,
        session_id=req.session_id,
        budget=Budget.from_dict(req.budget) if req.budget else None,
    )
    scheduler.start(mission.mission_id)

    if req.wait_seconds:
        try:
            await scheduler.wait_for(mission.mission_id, timeout=req.wait_seconds)
        except TimeoutError:
            pass   # still running; the client polls or watches the WebSocket

    refreshed = mission_store.get_mission(mission.mission_id) or mission
    return {"status": "success", **_mission_payload(refreshed, mission_store.list_tasks(mission.mission_id))}


@app.get("/api/v1/missions", tags=["missions"])
async def list_missions(_: Guarded, limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
    missions = mission_store.list_missions(limit=limit)
    return {"status": "success", "count": len(missions), "missions": [_mission_payload(m) for m in missions]}


@app.get("/api/v1/missions/{mission_id}", tags=["missions"])
async def get_mission(mission_id: str, _: Guarded) -> dict[str, Any]:
    mission = mission_store.get_mission(mission_id)
    if mission is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown mission_id.")
    return {"status": "success", **_mission_payload(mission, mission_store.list_tasks(mission_id))}


@app.get("/api/v1/missions/{mission_id}/messages", tags=["missions"])
async def get_mission_messages(mission_id: str, _: Guarded) -> dict[str, Any]:
    """The audited message bus for one mission -- who asked what of whom."""
    if mission_store.get_mission(mission_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown mission_id.")
    messages = mission_store.list_messages(mission_id)
    return {"status": "success", "count": len(messages), "messages": messages}


@app.post("/api/v1/missions/{mission_id}/cancel", tags=["missions"])
async def cancel_mission(mission_id: str, _: Guarded) -> dict[str, Any]:
    if not await scheduler.cancel(mission_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown or already-finished mission.")
    return {"status": "success", "mission_id": mission_id}


# --------------------------------------------------------------------------
# Agents, tools, approvals
# --------------------------------------------------------------------------


@app.get("/api/v1/agents", tags=["agents"])
async def list_agents(_: Guarded) -> dict[str, Any]:
    agents = [a.describe() for a in agent_registry.all()]
    return {"status": "success", "count": len(agents), "agents": agents}


@app.get("/api/v1/tools", tags=["agents"])
async def list_tools(_: Guarded) -> dict[str, Any]:
    tools = tool_registry.describe()
    return {"status": "success", "count": len(tools), "tools": tools}


@app.get("/api/v1/briefing", tags=["alerts"])
async def latest_briefing(_: Guarded) -> dict[str, Any]:
    """Delivery status for the latest daily briefing. The text stays on the mission."""
    from app.alerts import briefing as briefing_job

    return {"status": "success", "delivery": briefing_job.latest()}


@app.get("/api/v1/alerts", tags=["alerts"])
async def list_alerts(_: Guarded) -> dict[str, Any]:
    """Delivered in-app alerts. Quiet-hours rows are stored and not listed."""
    alerts = alert_store.inbox()
    return {"status": "success", "count": len(alerts), "alerts": alerts}


@app.get("/api/v1/adapters/health", tags=["adapters"])
async def adapters_health(_: Guarded) -> dict[str, Any]:
    """Circuit and last result for every registered adapter.

    This does not call the upstreams. Probing on every read would open
    circuits and spend rate limit on the observation itself.
    """
    report = adapter_registry.health()
    return {"status": "success", **report}


@app.get("/api/v1/approvals", tags=["agents"])
async def list_approvals(_: Guarded) -> dict[str, Any]:
    pending = mission_store.list_pending_approvals()
    return {"status": "success", "count": len(pending), "approvals": pending}


@app.post("/api/v1/approvals/{approval_id}", tags=["agents"])
async def decide_approval(approval_id: str, req: ApprovalRequest, _: Guarded) -> dict[str, Any]:
    """Approve or deny a parked dangerous action."""
    decision = ApprovalDecision.APPROVED if req.approve else ApprovalDecision.DENIED
    if not mission_store.decide_approval(approval_id, decision):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Unknown approval, or it was already decided."
        )
    return {"status": "success", "approval_id": approval_id, "decision": decision.value}


# --------------------------------------------------------------------------
# Memory
# --------------------------------------------------------------------------


@app.get("/api/v1/memory", tags=["memory"])
async def list_memory(
    _: Guarded,
    scope: str = Query(default="", max_length=16),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    """Everything Jarvis believes, for the Memory panel.

    A confidently recalled wrong fact is worse than no memory, so this is
    deliberately browsable and editable rather than opaque.
    """
    try:
        entries = memory_store.list_all(scope=scope, limit=limit)
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(entries), "entries": entries,
            "stats": memory_store.stats()}


@app.get("/api/v1/memory/search", tags=["memory"])
async def search_memory(
    _: Guarded,
    q: str = Query(min_length=1, max_length=1000),
    scope: str = Query(default="", max_length=16),
    scope_key: str = Query(default="", max_length=128),
    limit: int = Query(default=8, ge=1, le=50),
) -> dict[str, Any]:
    # Empty scope is the safe recall set. "all" is the owner's explicit browse.
    try:
        if scope == "all":
            outcome = memory_search.search(q, owner_all=True, limit=limit)
        elif scope == "mission" and not scope_key:
            outcome = memory_search.search(q, owner_mission=True, owner_inspect=True, limit=limit)
        else:
            outcome = memory_search.search(
                q, scope=scope, scope_key=scope_key, limit=limit,
            )
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "query": q, **outcome}


@app.post("/api/v1/memory", tags=["memory"], status_code=status.HTTP_201_CREATED)
async def write_memory(req: MemoryWriteRequest, _: Guarded) -> dict[str, Any]:
    try:
        entry = memory_store.write(
            req.scope, req.key, req.value,
            source="user",
            source_ref=req.source_ref,
            confidence=req.confidence,
            sensitivity=req.sensitivity,
            expires_at=req.expires_at,
        )
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "entry": entry}


@app.put("/api/v1/memory/{entry_id}", tags=["memory"])
async def update_memory(entry_id: str, req: MemoryUpdateRequest, _: Guarded) -> dict[str, Any]:
    try:
        entry = memory_store.update_by_id(entry_id, req.value)
    except memory_store.MemoryError_ as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown entry_id.")
    return {"status": "success", "entry": entry}


@app.delete("/api/v1/memory/{entry_id}", tags=["memory"])
async def delete_memory(entry_id: str, _: Guarded) -> dict[str, Any]:
    """Direct deletion by the user.

    No approval gate here: the gate exists to hold *agents* accountable to the
    human, and the human is the one calling this.
    """
    if not memory_store.delete_by_id(entry_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown entry_id.")
    return {"status": "success", "entry_id": entry_id}


@app.post("/api/v1/memory/retention", tags=["memory"])
async def purge_memory(_: Guarded) -> dict[str, Any]:
    """Run the retention job: hard-delete entries whose expires_at has passed."""
    return {"status": "success", "purged": memory_store.purge_expired()}


# --------------------------------------------------------------------------
# Todos
#
# Owner-facing, unlike missions: these are what Dhruv is doing, not what Jarvis
# is doing. Agents may file them (source="agent") but the focus rules in
# todos/store.py apply identically no matter who calls.
# --------------------------------------------------------------------------


@app.get("/api/v1/todos", tags=["todos"])
async def list_todos(
    _: Guarded,
    track: str = Query(default="", max_length=32),
    todo_status: str = Query(default="", max_length=16, alias="status"),
    active_only: bool = Query(default=False),
    include_done: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        todos = todo_store.list_todos(
            track=track or None,
            status=todo_status or None,
            active_only=active_only,
            include_done=include_done,
            limit=limit,
        )
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(todos), "todos": [t.to_dict() for t in todos]}


@app.get("/api/v1/todos/next", tags=["todos"])
async def next_todo(_: Guarded) -> dict[str, Any]:
    """The one thing to do now, or an honest nothing.

    Deliberately singular. A ranked list of ten is still a decision, and making
    that decision repeatedly is the tax this endpoint removes.
    """
    todo = todo_store.next_todo()
    summary = todo_store.track_summary()
    return {
        "status": "success",
        "todo": todo.to_dict() if todo else None,
        "active_tracks": summary["active_tracks"],
        "reason": summary["verdict"] if todo is None else "",
    }


@app.get("/api/v1/todos/summary", tags=["todos"])
async def todo_summary(_: Guarded) -> dict[str, Any]:
    return {"status": "success", **todo_store.track_summary()}


@app.post("/api/v1/todos", tags=["todos"], status_code=status.HTTP_201_CREATED)
async def create_todo(req: TodoCreateRequest, _: Guarded) -> dict[str, Any]:
    try:
        todo = todo_store.add(
            req.title,
            req.track,
            priority=req.priority,
            status=req.status,
            notes=req.notes,
            due_at=req.due_at,
            remind_at=req.remind_at,
            source=req.source,
        )
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "todo": todo.to_dict()}


@app.patch("/api/v1/todos/{todo_id}", tags=["todos"])
async def patch_todo(todo_id: str, req: TodoUpdateRequest, _: Guarded) -> dict[str, Any]:
    fields = req.model_dump(exclude_unset=True)
    try:
        todo = todo_store.update(todo_id, **fields)
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if todo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown todo_id.")
    return {"status": "success", "todo": todo.to_dict()}


@app.delete("/api/v1/todos/{todo_id}", tags=["todos"])
async def remove_todo(todo_id: str, _: Guarded) -> dict[str, Any]:
    if not todo_store.delete(todo_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown todo_id.")
    return {"status": "success", "todo_id": todo_id}


@app.post("/api/v1/todos/tracks/{track}", tags=["todos"])
async def set_track(track: str, req: TrackActiveRequest, _: Guarded) -> dict[str, Any]:
    """Activate or park a track.

    Returns 400 when the active limit is already reached. That refusal is the
    product, not an error — it names what is active so a real trade gets made.
    """
    try:
        result = todo_store.set_track_active(track, req.is_active, note=req.note)
    except TodoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", **result}


@app.post("/api/v1/todos/reminders/sweep", tags=["todos"])
async def sweep_reminders(_: Guarded) -> dict[str, Any]:
    """Send any reminders that have come due. Idempotent; safe on a timer."""
    return {"status": "success", **await todo_reminders.sweep()}


# --------------------------------------------------------------------------
# Reporting devices (the iPhone — D-013)
# --------------------------------------------------------------------------


@app.post("/api/v1/devices/checkin", tags=["devices"], status_code=status.HTTP_201_CREATED)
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
    return {"status": "success", "report": report}


@app.get("/api/v1/devices", tags=["devices"])
async def list_devices(_: Guarded) -> dict[str, Any]:
    devices = device_store.latest_per_device()
    return {"status": "success", "count": len(devices), "devices": devices}


@app.get("/api/v1/devices/{device_id}/reports", tags=["devices"])
async def device_reports(
    device_id: str, _: Guarded, limit: int = Query(default=50, ge=1, le=500)
) -> dict[str, Any]:
    reports = device_store.history(device_id, limit=limit)
    return {"status": "success", "count": len(reports), "reports": reports}


@app.delete("/api/v1/devices/{device_id}", tags=["devices"])
async def forget_device(device_id: str, _: Guarded) -> dict[str, Any]:
    """Wipe everything a device has reported."""
    removed = device_store.forget(device_id)
    if removed == 0:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No reports from that device.")
    return {"status": "success", "device_id": device_id, "removed": removed}


# --------------------------------------------------------------------------
# Skill requests: what chat could not do, ranked for sprint planning
# --------------------------------------------------------------------------


class SkillRequestStatus(BaseModel):
    status: str


@app.get("/api/v1/skill-requests", tags=["skills"])
async def list_skill_requests(_: Guarded, status_filter: str = Query(default="", alias="status")) -> dict[str, Any]:
    try:
        requests = gap_store.list_requests(status_filter)
    except GapError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(requests), "requests": requests}


@app.patch("/api/v1/skill-requests/{request_id}", tags=["skills"])
async def update_skill_request(request_id: str, req: SkillRequestStatus, _: Guarded) -> dict[str, Any]:
    try:
        found = gap_store.set_status(request_id, req.status)
    except GapError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown skill request.")
    return {"status": "success", "request_id": request_id, "new_status": req.status}
# Personal tasks
#
# Not mission steps and not the focus-todo list. Agents can only suggest.
# --------------------------------------------------------------------------


@app.get("/api/v1/tasks", tags=["tasks"])
async def list_work_tasks(
    _: Guarded,
    task_status: str = Query(default="", max_length=16, alias="status"),
    tag: str = Query(default="", max_length=32),
    include_done: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        tasks = work_task_store.list_tasks(
            status=task_status or None,
            tag=tag or None,
            include_done=include_done,
            limit=limit,
        )
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "count": len(tasks), "tasks": [item.to_dict() for item in tasks]}


@app.post("/api/v1/tasks", tags=["tasks"], status_code=status.HTTP_201_CREATED)
async def create_work_task(req: WorkTaskCreateRequest, _: Guarded) -> dict[str, Any]:
    try:
        task = work_task_store.create(
            req.title,
            actor="user",
            notes=req.notes,
            due_at=req.due_at,
            priority=req.priority,
            tags=req.tags,
            recurrence=req.recurrence,
            link_kind=req.link_kind,
            link_id=req.link_id,
        )
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "task": task.to_dict()}


@app.get("/api/v1/tasks/{task_id}", tags=["tasks"])
async def get_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    task = work_task_store.get(task_id)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task": task.to_dict()}


@app.patch("/api/v1/tasks/{task_id}", tags=["tasks"])
async def patch_work_task(task_id: str, req: WorkTaskUpdateRequest, _: Guarded) -> dict[str, Any]:
    try:
        task = work_task_store.update(task_id, **req.model_dump(exclude_unset=True))
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task": task.to_dict()}


@app.delete("/api/v1/tasks/{task_id}", tags=["tasks"])
async def delete_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    if not work_task_store.delete(task_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task_id": task_id}


@app.post("/api/v1/tasks/{task_id}/accept", tags=["tasks"])
async def accept_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    try:
        task = work_task_store.accept(task_id)
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    return {"status": "success", "task": task.to_dict()}


@app.post("/api/v1/tasks/{task_id}/complete", tags=["tasks"])
async def complete_work_task(task_id: str, _: Guarded) -> dict[str, Any]:
    try:
        result = work_task_store.complete(task_id)
    except TaskError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown task_id.")
    done, nxt = result
    return {
        "status": "success",
        "task": done.to_dict(),
        "next_task": nxt.to_dict() if nxt else None,
}


# --------------------------------------------------------------------------
# Fleet
# --------------------------------------------------------------------------


@app.post("/api/v1/project-workspaces", tags=["project-workspaces"], status_code=status.HTTP_201_CREATED)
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


@app.get("/api/v1/project-workspaces", tags=["project-workspaces"])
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


@app.get("/api/v1/project-workspaces/{workspace_id}", tags=["project-workspaces"])
async def get_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = workspace_store.get(workspace_id)
    if workspace is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Workspace not found.")
    return {"status": "success", "workspace": workspace.describe()}


@app.get("/api/v1/project-workspaces/{workspace_id}/inspect", tags=["project-workspaces"])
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


@app.get("/api/v1/project-workspaces/{workspace_id}/read", tags=["project-workspaces"])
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


@app.get("/api/v1/project-workspaces/{workspace_id}/search", tags=["project-workspaces"])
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


@app.post("/api/v1/project-workspaces/{workspace_id}/grants", tags=["project-workspaces"])
async def grant_project_workspace(
    workspace_id: str, req: WorkspaceGrantRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        created = workspace_access.grant(workspace, req.category, ttl_seconds=req.ttl_seconds)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "grant": created}


@app.get("/api/v1/project-workspaces/{workspace_id}/grants", tags=["project-workspaces"])
async def list_project_workspace_grants(workspace_id: str, _: Guarded) -> dict[str, Any]:
    _project_workspace(workspace_id)
    return {"status": "success", "grants": workspace_access.list_grants(workspace_id)}


@app.post("/api/v1/project-workspaces/{workspace_id}/grants/{grant_id}/revoke", tags=["project-workspaces"])
async def revoke_project_workspace_grant(workspace_id: str, grant_id: str, _: Guarded) -> dict[str, Any]:
    _project_workspace(workspace_id)
    if not workspace_access.revoke(grant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Grant not found.")
    return {"status": "success", "grant_id": grant_id}


@app.post("/api/v1/project-workspaces/{workspace_id}/intake", tags=["project-workspaces"])
async def intake_project_workspace(
    workspace_id: str, req: WorkspaceIntakeRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        # intake runs git clone/checkout — keep the event loop free.
        if req.local_path:
            updated = await asyncio.to_thread(
                workspace_intake.intake_local, workspace, req.local_path,
            )
        else:
            updated = await asyncio.to_thread(workspace_intake.intake_public, workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@app.get("/api/v1/project-workspaces/{workspace_id}/diff", tags=["project-workspaces"])
async def diff_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        diff = await asyncio.to_thread(workspace_changes.workspace_diff, workspace)
        return {"status": "success", "diff": diff}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@app.post("/api/v1/project-workspaces/{workspace_id}/patch", tags=["project-workspaces"])
async def patch_project_workspace(
    workspace_id: str, req: WorkspacePatchRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        patch = await asyncio.to_thread(
            workspace_changes.apply_patch, workspace, req.diff,
        )
        return {"status": "success", "patch": patch}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@app.post("/api/v1/project-workspaces/{workspace_id}/checks", tags=["project-workspaces"])
async def check_project_workspace(
    workspace_id: str, req: WorkspaceCheckRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        result = await asyncio.to_thread(
            workspace_checks.run_check,
            workspace,
            req.profile,
            network=req.network,
            preview=req.preview,
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "check": result}


@app.post("/api/v1/project-workspaces/{workspace_id}/repair", tags=["project-workspaces"])
async def repair_project_workspace(
    workspace_id: str, req: WorkspaceChecksRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        result = await asyncio.to_thread(
            workspace_repair.run_approved_checks,
            workspace,
            req.profiles,
            network=req.network,
        )
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "success", "repair": result}


@app.get("/api/v1/project-workspaces/{workspace_id}/activity", tags=["project-workspaces"])
async def project_workspace_activity(workspace_id: str, _: Guarded) -> dict[str, Any]:
    _project_workspace(workspace_id)
    return {"status": "success", "events": workspace_access.list_events(workspace_id)}


@app.post("/api/v1/project-workspaces/{workspace_id}/pause", tags=["project-workspaces"])
async def pause_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = await asyncio.to_thread(workspace_lifecycle.pause, workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@app.post("/api/v1/project-workspaces/{workspace_id}/resume", tags=["project-workspaces"])
async def resume_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = await asyncio.to_thread(workspace_lifecycle.resume, workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@app.post("/api/v1/project-workspaces/{workspace_id}/cancel", tags=["project-workspaces"])
async def cancel_project_workspace(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        updated = await asyncio.to_thread(workspace_lifecycle.cancel, workspace)
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return {"status": "success", "workspace": updated.describe()}


@app.get("/api/v1/project-workspaces/{workspace_id}/cleanup", tags=["project-workspaces"])
async def preview_project_workspace_cleanup(workspace_id: str, _: Guarded) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        cleanup = await asyncio.to_thread(workspace_lifecycle.cleanup_preview, workspace)
        return {"status": "success", "cleanup": cleanup}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@app.post("/api/v1/project-workspaces/{workspace_id}/cleanup", tags=["project-workspaces"])
async def cleanup_project_workspace(
    workspace_id: str, req: WorkspaceCleanupRequest, _: Guarded,
) -> dict[str, Any]:
    workspace = _project_workspace(workspace_id)
    try:
        cleaned = await asyncio.to_thread(
            workspace_lifecycle.cleanup, workspace, confirm=req.confirm,
        )
        return {"status": "success", **cleaned}
    except WorkspaceError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@app.get("/api/v1/nodes", tags=["fleet"])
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


@app.post("/api/v1/nodes/enrol", tags=["fleet"], status_code=status.HTTP_201_CREATED)
async def create_enrolment(req: EnrolmentRequest, _: Guarded) -> dict[str, Any]:
    """Mint a one-time join token. Shown once, expires in 30 minutes."""
    token = node_store.create_enrolment_token(req.label)
    return {
        "status": "success",
        "enrolment_token": token,
        "expires_in_minutes": node_store.ENROLMENT_TTL_MINUTES,
        "note": "Shown once. Give it to the node agent on first start.",
    }


@app.post("/api/v1/nodes/{node_id}/trust", tags=["fleet"])
async def set_node_trust(node_id: str, req: NodeTrustRequest, _: Guarded) -> dict[str, Any]:
    """Designate which node may run untrusted, model-generated code.

    Deliberately explicit: a node never becomes the sandbox by accident.
    """
    if not node_store.set_untrusted_ok(node_id, req.untrusted_ok):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown node_id.")
    return {"status": "success", "node_id": node_id, "untrusted_ok": req.untrusted_ok}


@app.post("/api/v1/nodes/dispatch", tags=["fleet"])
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
        # Route-level check so a halted fleet fails closed even if a caller
        # bypasses gateway.dispatch; gateway repeats the same guard.
        assert_dispatch_allowed()
        outcome = await gateway.dispatch(
            tool=tool.name,
            arguments=req.arguments,
            capability=tool.node_capability,
            untrusted=tool.untrusted,
            node_id=req.node_id,
            timeout=req.timeout,
        )
    except FleetHaltedError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    except NoNodeAvailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    return {"status": "success", "tool": tool.name, **outcome}


@app.delete("/api/v1/nodes/{node_id}", tags=["fleet"])
async def revoke_node(node_id: str, _: Guarded) -> dict[str, Any]:
    """Remove a node. Its secret stops working immediately."""
    if not node_store.revoke(node_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown node_id.")
    await gateway.detach(node_id)
    return {"status": "success", "node_id": node_id}


@app.get("/api/usage", tags=["telemetry"])
async def api_usage(
    _: Guarded,
    day: str = Query(default="", max_length=10),
    mission_id: str = Query(default="", max_length=80),
) -> dict[str, Any]:
    """Token and estimated-cost breakdowns for the day, each agent, and each mission.

    `day` is a UTC date, YYYY-MM-DD. Omit it and the agent and mission
    breakdowns are for today, while `daily` still lists every day on record.
    """
    if day and len(day) != 10:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "day must be YYYY-MM-DD")
    try:
        body = usage_ledger.report(day=day, mission_id=mission_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "day must be YYYY-MM-DD") from exc
    return {"status": "success", **body}


@app.get("/api/v1/telemetry/stats", tags=["telemetry"])
async def telemetry_stats(_: Guarded) -> dict[str, Any]:
    return {"status": "success", **telemetry.stats()}


@app.get("/api/v1/dataset/export", tags=["telemetry"])
async def export_dataset(_: Guarded) -> StreamingResponse:
    """Download logged trajectories as ShareGPT JSONL.

    Feeds straight into Unsloth / Axolotl / LLaMA-Factory.
    """
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    return StreamingResponse(
        telemetry.iter_sharegpt_jsonl(),
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="jarvis-dataset-{stamp}.jsonl"'},
    )


# --------------------------------------------------------------------------
# WebSocket
# --------------------------------------------------------------------------


@app.websocket("/ws/logs")
async def websocket_logs(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    passcode: str | None = Query(default=None),
) -> None:
    """Live telemetry stream.

    Browsers cannot set headers on a WebSocket handshake, so the session
    token (or the passcode, for clients that have not moved to sessions)
    arrives as a query parameter. Rejected before accept() so an
    unauthorised client never joins the broadcast set. HTTP headers are
    ignored here on purpose: the TestClient and some proxies attach the
    REST passcode header to the upgrade, and a bad query must still fail.
    """
    if authorize(token, passcode) != "ok":
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(websocket)
    await ws_manager.broadcast("system", "Log stream connected.")
    try:
        while True:
            # Browser WebSocket APIs do not expose protocol ping frames. A
            # small application heartbeat keeps idle proxy connections open.
            message = await websocket.receive_text()
            try:
                payload = json.loads(message)
            except (TypeError, ValueError):
                continue
            if isinstance(payload, dict) and payload.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        log.exception("websocket error")
        await ws_manager.disconnect(websocket)


@app.websocket("/ws/node")
async def websocket_node(websocket: WebSocket) -> None:
    """Node connection endpoint.

    A node joins with a one-time enrolment token, or reconnects with the
    node_id and secret it was issued. Authentication happens in the first
    message rather than the handshake, because a node agent can set neither
    headers nor cookies reliably across platforms.
    """
    await websocket.accept()
    node_id: str | None = None

    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=15)
        hello = json.loads(raw)
    except (TimeoutError, json.JSONDecodeError, WebSocketDisconnect):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    if hello.get("type") != "hello":
        await websocket.send_text(json.dumps({"type": "error", "error": "expected hello"}))
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    name = str(hello.get("name") or "unnamed-node")[:100]
    platform = str(hello.get("platform") or "linux")[:32]
    capabilities = parse_capabilities(hello.get("capabilities"))
    ram_mb = int(hello.get("ram_mb") or 0)
    cores = int(hello.get("cores") or 0)

    if hello.get("node_id") and hello.get("secret"):
        # Returning node.
        if not node_store.authenticate(hello["node_id"], hello["secret"]):
            await websocket.send_text(json.dumps({"type": "error", "error": "authentication failed"}))
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        node_id = hello["node_id"]
        node_store.update_presence(
            node_id, status=NodeStatus.ONLINE, capabilities=capabilities,
            ram_mb=ram_mb, cores=cores,
        )
        await websocket.send_text(json.dumps({"type": "welcome", "node_id": node_id}))

    elif hello.get("enrolment_token"):
        # New node joining for the first time.
        if not node_store.redeem_enrolment_token(hello["enrolment_token"]):
            await websocket.send_text(json.dumps({
                "type": "error", "error": "enrolment token invalid, expired, or already used",
            }))
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        node, secret = node_store.enrol(
            name=name, platform=platform, capabilities=capabilities,
            ram_mb=ram_mb, cores=cores,
        )
        node_id = node.node_id
        # The secret is shown exactly once; the node stores it for reconnects.
        await websocket.send_text(json.dumps({
            "type": "welcome", "node_id": node_id, "secret": secret,
        }))
        log.info("enrolled node %s (%s)", node.name, node_id)

    else:
        await websocket.send_text(json.dumps({
            "type": "error", "error": "hello needs either enrolment_token, or node_id and secret",
        }))
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await gateway.attach(node_id, websocket)
    await ws_manager.broadcast("node", f"Node online: {name}", node_id=node_id, name=name)

    try:
        while True:
            message = json.loads(await websocket.receive_text())
            reply = await gateway.handle_message(node_id, message)
            if reply is not None:
                await websocket.send_text(json.dumps(reply))
    except WebSocketDisconnect:
        pass
    except json.JSONDecodeError:
        await websocket.send_text(json.dumps({"type": "error", "error": "malformed JSON"}))
    except Exception:
        log.exception("node socket error for %s", node_id)
    finally:
        await gateway.detach(node_id)
        await ws_manager.broadcast("node", f"Node offline: {name}", node_id=node_id, name=name)


# --------------------------------------------------------------------------
# PWA
# --------------------------------------------------------------------------

# Mounted last so it never shadows an API route.
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "icons" / "icon-192.png", media_type="image/png")


@app.get("/manifest.json", include_in_schema=False)
async def manifest() -> FileResponse:
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
async def service_worker() -> FileResponse:
    # Must be served from the origin root to control the whole scope.
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )
