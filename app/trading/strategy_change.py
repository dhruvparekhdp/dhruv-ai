"""A strategy change is a proposal. This process does not apply it on an engine."""

from __future__ import annotations

from typing import Any


class ChangeRefusedError(RuntimeError):
    """The engine is not connected, so the change is not applied."""


def propose(*, engine: str, strategy: str, change: str, evidence: str) -> dict[str, Any]:
    return {
        "engine": engine,
        "strategy": strategy,
        "change": change,
        "evidence": evidence,
        "status": "proposed",
        "applied": False,
    }


def confirm(proposal: dict[str, Any]) -> dict[str, Any]:
    """Confirmation records the owner's yes. The engine still has to apply it."""
    if proposal.get("status") != "proposed":
        raise ChangeRefusedError("only a proposal can be confirmed")
    return {**proposal, "status": "confirmed", "applied": False, "engine_result": "unconfigured"}
