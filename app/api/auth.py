"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Header

from app.api.deps import Guarded
from app.api.schemas import (
    LoginRequest,
    PasscodeChangeRequest,
)
from app.core import auth_store
from app.core.config import get_settings
from app.core.security import (
    TOKEN_HEADER,
    attempt_login,
    auth_error,
    issue_token,
    presented_token,
    reset_auth_state,
    revoke_token,
)

log = logging.getLogger("jarvis")
router = APIRouter()

def _token_payload(token: str, expires_at: float) -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "success",
        "token_type": "bearer",
        "token": token,
        "expires_at": datetime.fromtimestamp(expires_at, UTC).isoformat(timespec="seconds"),
        "expires_in": settings.session_ttl_seconds,
    }


@router.post("/api/v1/auth/login", tags=["auth"])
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


@router.post("/api/v1/auth/logout", tags=["auth"])
async def logout(
    _: Guarded,
    x_jarvis_token: str | None = Header(default=None, alias=TOKEN_HEADER),
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    """Revoke the presented session token. A passcode-only call has nothing to revoke."""
    revoke_token(presented_token(x_jarvis_token, authorization))
    return {"status": "success"}


@router.post("/api/v1/auth/passcode", tags=["auth"])
async def change_passcode(req: PasscodeChangeRequest, _: Guarded) -> dict[str, str]:
    """Change the shared passcode after authenticating; persist only its verifier."""
    auth_store.set_passcode(req.new_passcode)
    # A passcode rotation invalidates every browser/API session immediately.
    reset_auth_state()
    return {"status": "success"}
