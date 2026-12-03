"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import hmac
import logging
import os
import secrets
import threading
import time
from urllib.parse import parse_qs

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.core import auth_store
from app.core.security import (
    is_loopback,
    reset_auth_state,
)

log = logging.getLogger("jarvis")
router = APIRouter()

_LOCAL_SETUP_TOKENS: dict[str, tuple[str, float]] = {}
_LOCAL_SETUP_LOCK = threading.Lock()
_LOCAL_SETUP_TTL_SECONDS = 15 * 60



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


@router.get("/local/passcode", response_class=HTMLResponse, include_in_schema=False)
async def local_passcode_setup_page(request: Request) -> HTMLResponse:
    """One-time first-passcode setup reachable only from the server itself."""
    if not _local_setup_client(request):
        raise HTTPException(status_code=404, detail="Not found")
    token = _new_local_setup_token(request.client.host if request.client else "")
    return _local_setup_page(token)


@router.post("/local/passcode", response_class=HTMLResponse, include_in_schema=False)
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
