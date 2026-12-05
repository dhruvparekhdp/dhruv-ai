"""Sprint S11: Voice session identity, device check-ins, and node safety tests."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.nodes import store as node_store
from app.nodes.gateway import NodeGateway
from app.nodes.models import NodeCapability, NodeStatus
from app.tools.registry import Capability, Risk, check_permission, registry
from app.voice.session import IST, daily_session_id, fresh_session_id


def _load_node_tools(
    tmp_path: Path, allow: tuple[str, ...] = ("echo",)
) -> tuple[types.ModuleType, Any]:
    spec = importlib.util.spec_from_file_location(
        "jarvis_node_agent_s11", "nodes/pc/agent.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["jarvis_node_agent_s11"] = module
    spec.loader.exec_module(module)
    return module, module.NodeTools([tmp_path], list(allow))


# --- 1. Device check-in, latest state, history, and forget/delete flow ----


def test_device_checkin_latest_history_and_forget_flow(client: TestClient) -> None:
    """Full lifecycle: check-in -> latest -> history -> forget -> 404."""
    r1 = client.post(
        "/api/v1/devices/checkin",
        json={
            "device_id": "iphone-s11",
            "name": "Dhruv iPhone",
            "platform": "ios",
            "model": "iPhone17,3",
            "os_version": "26.6.1",
            "app_version": "0.1",
            "via": "shortcuts_morning",
            "metrics": {"battery_level": 0.91, "charging": True, "network": "wifi"},
        },
    )
    assert r1.status_code == 201
    assert r1.json()["report"]["via"] == "shortcuts_morning"

    r2 = client.post(
        "/api/v1/devices/checkin",
        json={
            "device_id": "iphone-s11",
            "name": "Dhruv iPhone",
            "platform": "ios",
            "via": "app_open",
            "metrics": {"battery_level": 0.44, "charging": False, "network": "5g"},
        },
    )
    assert r2.status_code == 201

    # Latest state per device reflects newest report and total count.
    devices = client.get("/api/v1/devices").json()["devices"]
    by_id = {d["device_id"]: d for d in devices}
    assert "iphone-s11" in by_id
    assert by_id["iphone-s11"]["reports"] == 2
    assert by_id["iphone-s11"]["metrics"]["battery_level"] == 0.44
    assert by_id["iphone-s11"]["via"] == "app_open"

    # History is newest-first.
    history = client.get("/api/v1/devices/iphone-s11/reports").json()["reports"]
    assert [row["metrics"]["battery_level"] for row in history] == [0.44, 0.91]
    assert [row["via"] for row in history] == ["app_open", "shortcuts_morning"]

    # Forget wipes all history and subsequent delete returns 404.
    deleted = client.delete("/api/v1/devices/iphone-s11")
    assert deleted.status_code == 200
    assert deleted.json()["removed"] == 2
    assert client.get("/api/v1/devices/iphone-s11/reports").json()["reports"] == []
    assert client.get("/api/v1/devices").json()["count"] == 0
    assert client.delete("/api/v1/devices/iphone-s11").status_code == 404


# --- 2. Shared daily session identity (IST boundary + fresh nonce) --------


def test_shared_daily_session_id_respects_ist_day_boundary() -> None:
    """IST is UTC+5:30; 18:29 UTC is same IST day, 18:30 UTC and 23:30 UTC are next IST day."""
    before_midnight_ist = datetime(2026, 12, 4, 18, 29, tzinfo=UTC)
    at_midnight_ist = datetime(2026, 12, 4, 18, 30, tzinfo=UTC)
    late_utc = datetime(2026, 12, 4, 23, 30, tzinfo=UTC)

    assert daily_session_id(before_midnight_ist) == "dhruv:2026-12-04"
    assert daily_session_id(at_midnight_ist) == "dhruv:2026-12-05"
    assert daily_session_id(late_utc) == "dhruv:2026-12-05"


def test_shared_daily_session_id_is_identical_across_channel_timezones() -> None:
    """The same instant expressed in UTC, IST, or US-West yields one shared session id."""
    utc_time = datetime(2026, 12, 4, 23, 30, tzinfo=UTC)
    ist_time = utc_time.astimezone(IST)
    pst_time = utc_time.astimezone(timezone(timedelta(hours=-8)))

    assert daily_session_id(utc_time) == daily_session_id(ist_time)
    assert daily_session_id(ist_time) == daily_session_id(pst_time)
    assert daily_session_id(utc_time) == "dhruv:2026-12-05"


def test_daily_session_id_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        daily_session_id(datetime(2026, 12, 4, 23, 30))


def test_fresh_session_id_uses_nonce_and_never_reuses_daily_id() -> None:
    when = datetime(2026, 12, 4, 23, 30, tzinfo=UTC)
    daily = daily_session_id(when)
    fresh_a = fresh_session_id(when, nonce="voice-1")
    fresh_b = fresh_session_id(when, nonce="voice-2")

    assert fresh_a == f"{daily}:voice-1"
    assert fresh_b == f"{daily}:voice-2"
    assert fresh_a != daily
    assert fresh_a != fresh_b


# --- 3. Node enrolment replay rejection & fleet kill-switch / refusals ----


def test_node_enrolment_token_replay_is_rejected_over_ws(client: TestClient) -> None:
    """An enrolment token works once; replaying it is refused and creates no second node."""
    minted = client.post("/api/v1/nodes/enrol", json={"label": "lenovo-s11"})
    assert minted.status_code == 201
    token = minted.json()["enrolment_token"]

    with client.websocket_connect("/ws/node") as ws:
        ws.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "enrolment_token": token,
                    "name": "lenovo-s11",
                    "platform": "linux",
                    "capabilities": ["EXECUTE"],
                }
            )
        )
        welcome = json.loads(ws.receive_text())
        assert welcome["type"] == "welcome"

    with client.websocket_connect("/ws/node") as ws:
        ws.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "enrolment_token": token,
                    "name": "lenovo-replay",
                    "platform": "linux",
                    "capabilities": ["EXECUTE"],
                }
            )
        )
        reply = json.loads(ws.receive_text())
        assert reply["type"] == "error"

    listing = client.get("/api/v1/nodes").json()
    assert listing["count"] == 1
    assert listing["nodes"][0]["name"] == "lenovo-s11"


def test_fleet_kill_switch_revoke_blocks_reconnect_and_boot_marks_offline(
    client: TestClient,
) -> None:
    """Revoking a node kills its secret immediately; boot reconciliation marks all nodes offline."""
    token = client.post("/api/v1/nodes/enrol", json={"label": "worker"}).json()["enrolment_token"]
    with client.websocket_connect("/ws/node") as ws:
        ws.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "enrolment_token": token,
                    "name": "worker-1",
                    "capabilities": ["EXECUTE"],
                }
            )
        )
        welcome = json.loads(ws.receive_text())
    node_id, secret = welcome["node_id"], welcome["secret"]

    # Revoke acts as an immediate per-node kill-switch.
    revoked = client.delete(f"/api/v1/nodes/{node_id}")
    assert revoked.status_code == 200
    assert client.get("/api/v1/nodes").json()["count"] == 0

    with client.websocket_connect("/ws/node") as ws:
        ws.send_text(json.dumps({"type": "hello", "node_id": node_id, "secret": secret}))
        assert json.loads(ws.receive_text())["type"] == "error"

    # Boot kill-switch marks any persisted ONLINE node OFFLINE.
    node, _ = node_store.enrol(
        name="worker-2", platform="linux", capabilities={NodeCapability.EXECUTE}
    )
    online = node_store.get(node.node_id)
    assert online is not None
    assert online.status is NodeStatus.ONLINE
    assert node_store.mark_all_offline() == 1
    offline = node_store.get(node.node_id)
    assert offline is not None
    assert offline.status is NodeStatus.OFFLINE


def test_unapproved_tools_and_secret_reads_are_refused(
    client: TestClient, tmp_path: Path
) -> None:
    """API rejects non-node tools; node agent blocks unknown tools, shell escapes, and path escapes."""
    # Non-node tool refused at fleet dispatch boundary.
    resp = client.post("/api/v1/nodes/dispatch", json={"tool": "memory.read", "arguments": {}})
    assert resp.status_code == 400
    assert "not a node tool" in resp.json()["detail"]

    # Dangerous node tools require human approval at the tool permission boundary.
    for tool_name in ("shell.exec", "fs.delete"):
        tool = registry.get(tool_name)
        assert tool is not None
        assert tool.risk is Risk.DANGEROUS
        verdict = check_permission(
            tool,
            granted_capabilities={Capability.READ, Capability.WRITE, Capability.EXECUTE},
            allowed_tools=[tool_name],
        )
        assert verdict.allowed
        assert verdict.needs_approval

    # Node-side enforcement refuses unapproved tools, non-allowlisted commands, and secret file reads.
    module, tools = _load_node_tools(tmp_path, allow=("echo",))
    with pytest.raises(module.ToolError, match="does not implement"):
        tools.run("browser.open", {"url": "http://127.0.0.1:8000"})
    with pytest.raises(module.ToolError, match="not in this node's shell allowlist"):
        tools.shell_exec("cat /etc/shadow")
    with pytest.raises(module.ToolError, match="outside the allowed roots"):
        tools.fs_read("/etc/passwd")
    with pytest.raises(module.ToolError, match="outside the allowed roots"):
        tools.fs_read(str(tmp_path / ".." / ".env"))


async def test_untrusted_node_dispatch_refused_without_explicit_consent(agents: Any) -> None:
    """A node without untrusted_ok=True is never selected for untrusted work."""
    node_store.init_db()
    gw = NodeGateway()
    node, _ = node_store.enrol(
        name="host-db", platform="linux", capabilities={NodeCapability.EXECUTE}
    )

    class _DummySocket:
        async def send_text(self, text: str) -> None:
            pass

        async def close(self) -> None:
            pass

    await gw.attach(node.node_id, _DummySocket())  # type: ignore[arg-type]
    assert gw.select(NodeCapability.EXECUTE, untrusted=True) is None
