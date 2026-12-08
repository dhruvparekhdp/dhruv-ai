"""Load versioned portal playbooks from package YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_PLAYBOOK_DIR = Path(__file__).resolve().parent / "playbooks"
_VALID_RISK = frozenset({"routine", "major"})


class PlaybookError(ValueError):
    """Missing or invalid playbook."""


def load_playbook(name: str) -> dict[str, Any]:
    stem = (name or "").strip()
    if not stem or "/" in stem or stem.startswith("."):
        raise PlaybookError("invalid playbook name")
    path = _PLAYBOOK_DIR / f"{stem}.yaml"
    if not path.is_file():
        raise PlaybookError(f"playbook not found: {stem}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise PlaybookError("playbook must be a mapping")
    playbook_risk(raw)
    return raw


def playbook_risk(playbook: dict[str, Any]) -> str:
    risk = str(playbook.get("risk") or "major").strip().lower()
    if risk not in _VALID_RISK:
        raise PlaybookError(f"risk must be routine|major, got {risk!r}")
    return risk