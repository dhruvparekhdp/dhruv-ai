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
import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from agency.migrate import migrate_up
from agency.router import router as agency_router
from agency.seed import seed_if_empty
from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agent.orchestrator import orchestrator
from app.agents.registry import registry as agent_registry
from app.alerts import store as alert_store
from app.api.adapters import router as adapters_router
from app.api.agents import approvals_router as agents_approvals_router
from app.api.agents import catalog_router as agents_catalog_router
from app.api.alerts import router as alerts_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.devices import router as devices_router
from app.api.fleet import router as fleet_router
from app.api.local_setup import local_passcode_setup_page as local_passcode_setup_page
from app.api.local_setup import router as local_setup_router
from app.api.memory import router as memory_router
from app.api.missions import router as missions_router
from app.api.mood import router as mood_router
from app.api.project_workspaces import router as project_workspaces_router
from app.api.settings import router as settings_router
from app.api.skills import router as skills_router
from app.api.system import router as system_router
from app.api.tasks import router as tasks_router
from app.api.telemetry import feedback_router as telemetry_feedback_router
from app.api.telemetry import usage_router as telemetry_usage_router
from app.api.todos import router as todos_router
from app.brain.routes import router as brain_router
from app.channels import telegram as telegram_channel
from app.core import auth_store, provider_secrets
from app.core import usage as usage_ledger
from app.core.config import get_settings
from app.core.correlation import CorrelationMiddleware
from app.core.http_guard import (
    RequestGuardMiddleware,
    SecurityHeadersMiddleware,
    cors_middleware_config,
    server_error_response,
)
from app.core.security import (
    AuthGateMiddleware,
    StartupRefused,
    authorize,
    enforce_startup_policy,
)
from app.core.structured_log import configure_logging
from app.core.telemetry import telemetry
from app.devices import store as device_store
from app.gaps import store as gap_store
from app.memory import store as memory_store
from app.missions import store as mission_store
from app.nodes import store as node_store
from app.nodes.gateway import gateway
from app.nodes.models import NodeStatus, parse_capabilities
from app.schedule import jobs as schedule_jobs
from app.schedule import runner as schedule_runner
from app.schedule import store as schedule_store
from app.services.websocket_manager import ws_manager
from app.todos import seed as todo_seed
from app.todos import store as todo_store
from app.tools import cloud as _cloud_tools  # noqa: F401 - import registers the tools
from app.tools import node as _node_tools  # noqa: F401 - import registers the tools
from app.tools.registry import registry as tool_registry
from app.watchers import store as watcher_store
from app.work_tasks import store as work_task_store
from app.workspaces import access as workspace_access
from app.workspaces import store as workspace_store

configure_logging()
log = logging.getLogger("jarvis")

STATIC_DIR = Path(__file__).parent / "static"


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

    init_brain()
    usage_ledger.init_db()
    mission_store.init_db()
    memory_store.init_db()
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
app.include_router(system_router)
app.include_router(auth_router)
app.include_router(settings_router)
app.include_router(local_setup_router)
app.include_router(chat_router)
app.include_router(mood_router)
app.include_router(telemetry_feedback_router)
app.include_router(missions_router)
app.include_router(agents_catalog_router)
app.include_router(alerts_router)
app.include_router(adapters_router)
app.include_router(agents_approvals_router)
app.include_router(memory_router)
app.include_router(todos_router)
app.include_router(devices_router)
app.include_router(skills_router)
app.include_router(tasks_router)
app.include_router(project_workspaces_router)
app.include_router(fleet_router)
app.include_router(telemetry_usage_router)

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


@app.get("/memory-review", include_in_schema=False)
async def memory_review() -> FileResponse:
    # The owner's review desk for queued memory proposals. It writes only through
    # the passcode-gated /api/v1/memory/candidates routes the PWA already uses.
    return FileResponse(STATIC_DIR / "memory-review.html", media_type="text/html")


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
