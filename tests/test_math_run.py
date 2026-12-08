"""math.run local subprocess execution."""

from __future__ import annotations

import pytest

import app.tools.cloud  # noqa: F401 - registers math.run
from app.tools.executor import execute_tool
from app.tools.registry import Capability


async def _math(code: str) -> str:
    return await execute_tool(
        "math.run",
        {"code": code},
        granted_capabilities={Capability.READ},
        allowed_tools=["math.run"],
        mission_id="",
        agent_id="assistant",
    )


@pytest.mark.asyncio
async def test_simple_arithmetic() -> None:
    out = await _math("print(2 + 2)")
    assert out.strip() == "4"


@pytest.mark.asyncio
async def test_compound_interest_quarterly() -> None:
    code = """
P = 500_000
r = 0.08
years = 7
n = 4
A = P * (1 + r / n) ** (n * years)
print(f"{A:.2f}")
"""
    out = await _math(code)
    assert out.strip() == "870512.10"


@pytest.mark.asyncio
async def test_import_socket_is_refused() -> None:
    out = await _math("import socket\nsocket.socket()")
    assert out.startswith("[error:")
    assert "math.run failed" in out or "not allowed" in out


@pytest.mark.asyncio
async def test_syntax_error_is_honest() -> None:
    out = await _math("print(+")
    assert out.startswith("[error:")
    assert "math.run failed" in out


@pytest.mark.asyncio
async def test_empty_code_refused() -> None:
    out = await _math("   ")
    assert out.startswith("[error:")
    assert "code is required" in out