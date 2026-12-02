"""The character contract lives in a file Dhruv can edit, not only in code."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

_REQUIRED = ("version", "name", "owner", "voice", "values", "disagreement", "never")


class PersonaError(ValueError):
    """The persona file is missing or does not match the contract."""


def persona_path() -> Path:
    override = os.environ.get("JARVIS_PERSONA_FILE", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "config" / "persona.yaml"


def load_persona(path: Path | None = None) -> dict[str, Any]:
    """Read and validate the persona. A bad file is a startup failure."""
    source = path or persona_path()
    try:
        raw = yaml.safe_load(source.read_text(encoding="utf-8"))
    except OSError as exc:
        raise PersonaError(f"persona file cannot be read: {source}") from exc
    except yaml.YAMLError as exc:
        raise PersonaError(f"persona file is not valid YAML: {source}") from exc
    if not isinstance(raw, dict):
        raise PersonaError("persona file must be a mapping")
    missing = [key for key in _REQUIRED if not raw.get(key)]
    if missing:
        raise PersonaError(f"persona file is missing {', '.join(missing)}")
    if not isinstance(raw["never"], list) or not all(isinstance(item, str) for item in raw["never"]):
        raise PersonaError("persona never-list must be strings")
    return raw


def render_persona(data: dict[str, Any] | None = None) -> str:
    """The lines the model sees. A change in the file changes this text."""
    persona = data if data is not None else load_persona()
    never = "\n".join(f"- {item}" for item in persona["never"])
    voice = ", ".join(str(item) for item in persona.get("voice") or [])
    return (
        f"Persona {persona['name']} for {persona['owner']} (version {persona['version']}).\n"
        f"Voice: {voice}.\n"
        f"Disagreement: {persona['disagreement']}\n"
        f"Never:\n{never}"
    )
