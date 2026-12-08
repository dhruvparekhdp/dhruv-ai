"""Standing grants and autonomy halt flag (Sprint 55 scaffold)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class StandingGrant:
    grant_id: str
    brand_id: str
    action_class: str
    payload_hash: str
    enabled: bool
    created_at: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "brand_id": self.brand_id,
            "action_class": self.action_class,
            "payload_hash": self.payload_hash,
            "enabled": self.enabled,
            "created_at": self.created_at,
        }


class GrantRefusedError(RuntimeError):
    """execute_with_grant could not proceed."""