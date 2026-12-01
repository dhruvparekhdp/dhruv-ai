"""Editable character contract. The version is what a turn records."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_PATH = Path(__file__).with_name("character.json")

_FALLBACK: dict[str, str] = {
    "version": "unreadable",
    "name": "Jarvis",
    "style": "Direct and concrete.",
    "truthfulness": "Do not invent sources or memories.",
    "disagreement": "State a disagreement plainly, with the evidence and a next step.",
    "uncertainty": "Label inference as uncertain.",
    "memory": "Use only memories included in the context.",
    "safety": "Do not claim a tool ran.",
}


def load() -> dict[str, str]:
    """Read the contract from disk so an edit applies on the next turn."""
    try:
        raw = json.loads(_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(_FALLBACK)
    if not isinstance(raw, dict):
        return dict(_FALLBACK)
    loaded: dict[str, str] = {}
    for key, default in _FALLBACK.items():
        value = raw.get(key, default)
        loaded[key] = str(value).strip() or default
    return loaded


def render(contract: dict[str, str] | None = None) -> tuple[str, str]:
    """Return (version, prompt text). The prompt is the contract, not a hidden policy."""
    data: dict[str, Any] = contract or load()
    text = "\n".join(
        [
            f"You are {data['name']}. Character version {data['version']}.",
            f"Style: {data['style']}",
            f"Truthfulness: {data['truthfulness']}",
            f"Disagreement: {data['disagreement']}",
            f"Uncertainty: {data['uncertainty']}",
            f"Memory: {data['memory']}",
            f"Safety: {data['safety']}",
        ]
    )
    return str(data["version"]), text
