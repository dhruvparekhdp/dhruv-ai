"""HTTP routes moved out of app.main without a behaviour change."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

# Tests reload app.agent.orchestrator per case. A bound name would keep the old instance.
import app.agent.orchestrator as orchestrator_module
from app.api.deps import Guarded
from app.api.schemas import (
    ProviderKeyRequest,
    ProviderRequest,
    ProviderToggleRequest,
)
from app.core import provider_secrets

log = logging.getLogger("jarvis")
router = APIRouter()


@router.get("/api/v1/settings/providers", tags=["settings"])
async def provider_settings(_: Guarded) -> dict[str, Any]:
    return {"providers": provider_secrets.status()}


@router.post("/api/v1/settings/providers/reveal", tags=["settings"])
async def reveal_provider_key(req: ProviderRequest, _: Guarded) -> dict[str, str]:
    try:
        return {"api_key": provider_secrets.reveal(req.provider)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/v1/settings/providers/test", tags=["settings"])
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
        "message": (f"Provider check returned HTTP {response.status_code}. Verify the key and provider settings."),
    }


@router.put("/api/v1/settings/providers", tags=["settings"])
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
    orchestrator_module.orchestrator.reload_provider_engines()
    return {"providers": provider_secrets.status()}


@router.patch("/api/v1/settings/providers", tags=["settings"])
async def toggle_provider(req: ProviderToggleRequest, _: Guarded) -> dict[str, Any]:
    try:
        provider_secrets.set_enabled(req.provider, req.enabled)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    orchestrator_module.orchestrator.reload_provider_engines()
    return {"providers": provider_secrets.status()}


@router.delete("/api/v1/settings/providers/{provider}", tags=["settings"])
async def clear_provider_key(provider: str, _: Guarded) -> dict[str, Any]:
    try:
        provider_secrets.clear(provider)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    orchestrator_module.orchestrator.reload_provider_engines()
    return {"providers": provider_secrets.status()}
