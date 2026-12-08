"""Grant executor stub — all DANGEROUS outbound should pass through here eventually."""

from __future__ import annotations

from typing import Any

from app.agency_autonomy.models import GrantRefusedError
from app.agency_autonomy import store


def execute_with_grant(
    *,
    brand_id: str,
    action_class: str,
    payload_hash: str,
) -> dict[str, Any]:
    """Refuse when halted or when no standing grant matches the action class + hash."""
    if store.is_halted():
        raise GrantRefusedError("agency autonomy is halted; no grant-backed action will run")
    grant = store.find_grant(brand_id, action_class, payload_hash)
    if grant is None:
        raise GrantRefusedError(
            f"no standing grant for brand={brand_id} class={action_class} "
            f"hash={payload_hash[:12]}…"
        )
    return {
        "status": "allowed",
        "grant_id": grant.grant_id,
        "brand_id": brand_id,
        "action_class": action_class,
        "payload_hash": payload_hash,
    }