"""Only a declared job can be planned. The command is an argument list, never a shell line."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


class CatalogError(ValueError):
    """The job is not in the catalog or the parameters are outside it."""


def validate_entry(entry: dict[str, Any]) -> None:
    for key in ("id", "command", "params"):
        if key not in entry:
            raise CatalogError(f"job is missing {key}")
    if not isinstance(entry["command"], list) or not entry["command"]:
        raise CatalogError("command must be an argument list")
    if any(not isinstance(part, str) or any(char in part for char in "|&;`$") for part in entry["command"]):
        raise CatalogError("command contains a shell character")


def plan(catalog: list[dict[str, Any]], job_id: str, params: dict[str, str]) -> list[str]:
    """Build argv for one declared job. Unknown jobs and out-of-range values are refused."""
    match = next((entry for entry in catalog if entry.get("id") == job_id), None)
    if match is None:
        raise CatalogError(f"{job_id} is not a declared job")
    validate_entry(match)
    argv = list(match["command"])
    for name, raw in params.items():
        spec = match["params"].get(name)
        if spec is None:
            raise CatalogError(f"{name} is not a parameter of {job_id}")
        if any(char in raw for char in "|&;`$"):
            raise CatalogError(f"{name} contains a shell character")
        if spec.get("type") == "int":
            number = int(raw)
            if number < int(spec["min"]) or number > int(spec["max"]):
                raise CatalogError(f"{name} must be between {spec['min']} and {spec['max']}")
        if spec.get("type") == "number":
            number_d = Decimal(raw)
            if number_d < Decimal(str(spec["min"])) or number_d > Decimal(str(spec["max"])):
                raise CatalogError(f"{name} must be between {spec['min']} and {spec['max']}")
        argv.extend([f"--{name}", raw])
    return argv
