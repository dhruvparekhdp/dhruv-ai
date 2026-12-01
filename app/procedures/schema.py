"""A procedure is a reviewed document. It does not grant a tool."""

from __future__ import annotations

from typing import Any


class ProcedureError(ValueError):
    """The procedure cannot be saved."""


def validate_procedure(raw: dict[str, Any]) -> dict[str, Any]:
    if raw.get("status") != "reviewed":
        raise ProcedureError("only a reviewed procedure can be saved")
    for key in ("id", "version", "steps"):
        if not raw.get(key):
            raise ProcedureError(f"procedure is missing {key}")
    if not isinstance(raw["steps"], list):
        raise ProcedureError("steps must be a list")
    return {
        "id": str(raw["id"]),
        "version": str(raw["version"]),
        "status": "reviewed",
        "executable": False,
    }
