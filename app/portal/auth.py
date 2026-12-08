"""Portal tokens — separate from the owner passcode / session token."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any

_PORTAL_PURPOSE = b"jarvis-portal-v1"
_DEFAULT_TTL = 7 * 24 * 60 * 60


class PortalTokenError(ValueError):
    """Invalid or expired portal token."""


def _secret() -> bytes:
    raw = os.getenv("JARVIS_PORTAL_SECRET", "").strip()
    if raw:
        return raw.encode()
    # Distinct from JARVIS_PASSCODE — portal tokens must not double as owner login.
    return hashlib.sha256(b"jarvis-portal-dev-only").digest()


def create_portal_token(
    client_id: str,
    caps: list[str],
    *,
    ttl_seconds: int = _DEFAULT_TTL,
) -> str:
    cid = (client_id or "").strip()
    if not cid:
        raise PortalTokenError("client_id required")
    now = int(time.time())
    payload = {
        "sub": cid,
        "caps": sorted({c.strip() for c in caps if c and c.strip()}),
        "exp": now + max(60, ttl_seconds),
        "iat": now,
        "typ": "portal",
    }
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def parse_portal_token(token: str) -> dict[str, Any]:
    text = (token or "").strip()
    if not text or text.count(".") != 1:
        raise PortalTokenError("malformed token")
    body, sig = text.split(".", 1)
    expected = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise PortalTokenError("bad signature")
    pad = "=" * (-len(body) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + pad))
    except (json.JSONDecodeError, ValueError) as exc:
        raise PortalTokenError("bad payload") from exc
    if payload.get("typ") != "portal":
        raise PortalTokenError("not a portal token")
    if int(payload.get("exp", 0)) < int(time.time()):
        raise PortalTokenError("expired")
    return {
        "client_id": payload["sub"],
        "caps": list(payload.get("caps") or []),
        "exp": payload["exp"],
    }