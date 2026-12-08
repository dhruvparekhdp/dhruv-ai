"""Connector credential lifecycle (Sprint 59 scaffold)."""

from __future__ import annotations

from typing import Any


def mark_expired(account: dict[str, Any]) -> dict[str, Any]:
    """Mark an account expired — publishes must refuse until reconnect."""
    updated = dict(account)
    updated["auth"] = "expired"
    return updated


def revoke(account: dict[str, Any]) -> dict[str, Any]:
    """Revoke credentials. Secret refs are cleared in the store layer later."""
    updated = dict(account)
    updated["auth"] = "revoked"
    updated["credential_secret_ids"] = []
    return updated


def retract(platform_post_id: str, *, platform: str = "fixture") -> dict[str, Any]:
    """Retract a published post. Live adapters are not wired in this scaffold."""
    if not platform_post_id:
        return {"status": "error", "reason": "platform_post_id required"}
    if platform == "fixture":
        return {"status": "retracted", "platform_post_id": platform_post_id}
    return {
        "status": "unavailable",
        "reason": f"retract not configured for platform {platform}",
    }