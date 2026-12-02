"""The first-passcode page is reachable only from the machine itself."""

from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.main import local_passcode_setup_page


def _request(host: str, headers: list[tuple[bytes, bytes]] | None = None) -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/local/passcode",
            "raw_path": b"/local/passcode",
            "query_string": b"",
            "headers": headers or [],
            "client": (host, 50000),
            "server": ("127.0.0.1", 80),
        }
    )


def test_proxied_or_configured_passcode_cannot_open_setup(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.get("/local/passcode").status_code == 404

    async def page(host: str, headers: list[tuple[bytes, bytes]] | None = None) -> int:
        try:
            response = await local_passcode_setup_page(_request(host, headers))
        except HTTPException as exc:
            return exc.status_code
        return response.status_code

    assert asyncio.run(page("127.0.0.1", [(b"x-forwarded-for", b"203.0.113.8")])) == 404
    assert asyncio.run(page("127.0.0.1", [(b"forwarded", b"for=127.0.0.1")])) == 404
    assert asyncio.run(page("127.0.0.1", [(b"x-real-ip", b"203.0.113.8")])) == 404
    assert asyncio.run(page("127.0.0.1")) == 404
    assert asyncio.run(page("203.0.113.9")) == 404

    monkeypatch.delenv("JARVIS_PASSCODE", raising=False)
    opened = asyncio.run(local_passcode_setup_page(_request("127.0.0.1")))
    assert opened.status_code == 200
    assert "setup_token" in bytes(opened.body).decode()

    monkeypatch.setenv("JARVIS_PASSCODE", "already-configured")
    monkeypatch.setenv("JARVIS_LOCAL_RESET", "1")
    reset = asyncio.run(local_passcode_setup_page(_request("127.0.0.1")))
    assert reset.status_code == 200
