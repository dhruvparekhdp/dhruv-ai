"""Deterministic publish for tests — no network."""

from __future__ import annotations

from typing import Any

from app.agency_autonomy import halt as autonomy_halt


class PublishRefusedError(RuntimeError):
    """Publish blocked by policy or connector state."""


def fixture_publish(
    *,
    brand_id: str,
    account_id: str,
    body: str,
    item_id: str | None = None,
) -> dict[str, Any]:
    """Record a fixture post. Refuses when autonomy halt is on for the brand."""
    try:
        autonomy_halt.assert_routine_allowed(brand_id)
    except autonomy_halt.AgencyHaltedError as exc:
        raise PublishRefusedError(str(exc)) from exc
    text = (body or "").strip()
    if not text:
        raise PublishRefusedError("empty body refused")
    if not account_id:
        raise PublishRefusedError("account_id required")
    post_id = f"fix_{account_id}_{hash(text) & 0xFFFF_FFFF:08x}"
    return {
        "status": "published",
        "platform_post_id": post_id,
        "url": f"https://fixture.example/{post_id}",
        "item_id": item_id,
        "brand_id": brand_id,
    }