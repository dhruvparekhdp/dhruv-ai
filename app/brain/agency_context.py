"""Agency context pack for brain tasks (Sprint 66 scaffold)."""

from __future__ import annotations

from typing import Any


def agency_context_pack(brand_id: str) -> dict[str, Any]:
    """Placeholder voice + gap summary until vault and brand profile wire in."""
    brand = (brand_id or "").strip()
    if not brand:
        return {"status": "unavailable", "reason": "brand_id required"}
    return {
        "brand_id": brand,
        "voice": {
            "status": "placeholder",
            "description": "",
            "words_to_use": [],
            "words_to_avoid": [],
        },
        "gaps": {
            "status": "placeholder",
            "items": [],
            "note": "vault brand kit not linked",
        },
    }