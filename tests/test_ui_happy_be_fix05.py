"""BE-FIX-05: fleet kill switch blocks node dispatch."""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from app.fleet.kill import FleetHaltedError, assert_dispatch_allowed, halt, resume
from app.nodes.gateway import NodeGateway
from app.nodes.models import NodeCapability


def test_gateway_dispatch_checks_kill_switch() -> None:
    source = inspect.getsource(NodeGateway.dispatch)
    assert "assert_dispatch_allowed" in source


@pytest.mark.asyncio
async def test_gateway_dispatch_raises_when_halted() -> None:
    resume()
    halt()
    gateway = NodeGateway()
    try:
        with pytest.raises(FleetHaltedError, match="kill switch"):
            await gateway.dispatch(
                tool="system.stats",
                arguments={},
                capability=NodeCapability.EXECUTE,
            )
    finally:
        resume()


def test_nodes_dispatch_route_returns_503_when_halted(client: Any) -> None:
    resume()
    halt()
    try:
        response = client.post(
            "/api/v1/nodes/dispatch",
            json={"tool": "system.stats", "arguments": {}},
        )
        assert response.status_code == 503
        assert "kill" in response.json()["detail"].lower() or "fleet" in response.json()["detail"].lower()
    finally:
        resume()


def test_assert_dispatch_allowed_still_works_when_resumed() -> None:
    resume()
    assert_dispatch_allowed()
