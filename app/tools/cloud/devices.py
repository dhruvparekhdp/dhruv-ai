"""Device and fleet status, read-only.

Phones only report (D-013); nodes execute. Both are things the user calls "my
devices", so one tool answers with both, labelled, and says how old each
report is. A battery level from yesterday stated as current is a fabrication.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from app.devices import store as device_store
from app.tools.policy import PolicyLevel
from app.tools.registry import Capability, Risk, tool


def _age(timestamp: str) -> str:
    try:
        then = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return "unknown age"
    if then.tzinfo is None:
        then = then.replace(tzinfo=UTC)
    minutes = int((datetime.now(UTC) - then).total_seconds() // 60)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    if minutes < 48 * 60:
        return f"{minutes // 60} h ago"
    return f"{minutes // (24 * 60)} days ago"


@tool(
    name="devices.status",
    description=(
        "Latest state of the user's devices: phone check-ins (iPhone/Android battery, "
        "network, OS and other reported metrics) and enrolled machines (online/offline, "
        "capabilities). Use this whenever the user asks about their phone, devices, "
        "battery or machines. Each entry includes how old the report is."
    ),
    parameters={"type": "object", "properties": {}},
    capability=Capability.READ,
    risk=Risk.SAFE,
    policy=PolicyLevel.READ,
)
async def devices_status_tool(**_: Any) -> str:
    phones = [
        {
            "name": report["name"] or report["device_id"],
            "platform": report["platform"],
            "model": report["model"],
            "os_version": report["os_version"],
            "reported": f"{report['created_at']} ({_age(report['created_at'])})",
            "via": report["via"],
            "metrics": report["metrics"],
            "total_reports": report["reports"],
        }
        for report in device_store.latest_per_device()
    ]

    # Imported here so this tool still answers about phones when the node
    # subsystem is not initialised.
    from app.nodes import store as node_store
    from app.nodes.gateway import gateway

    try:
        nodes = node_store.list_nodes()
    except Exception:  # noqa: BLE001 -- driver errors can carry the connection URL
        nodes = None
    machines: list[dict[str, Any]] | str = "machine registry unavailable" if nodes is None else [
        {
            "name": node.name,
            "platform": node.platform,
            "connected": gateway.is_connected(node.node_id),
            "last_seen": f"{node.last_seen} ({_age(node.last_seen)})" if node.last_seen else "never",
            "capabilities": sorted(c.value for c in node.capabilities),
            "metrics": node.metrics,
        }
        for node in nodes
    ]

    if not phones and not machines:
        return "No devices have checked in and no machines are enrolled."
    return json.dumps({"phones": phones, "machines": machines}, ensure_ascii=False, default=str)
