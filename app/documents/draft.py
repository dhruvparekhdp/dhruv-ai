"""The model sees placeholder names. Jarvis fills the values afterwards."""

from __future__ import annotations

import re

_TOKEN = re.compile(r"\{([a-z0-9_]+)\}")


class DraftError(ValueError):
    """The draft used a placeholder this document does not have."""


def provider_request(*, request: str, placeholders: list[str]) -> str:
    """The text sent to a model. Values are not an argument of this function."""
    names = ", ".join(placeholders)
    return (
        f"{request}\n"
        "Use only these placeholders. Do not invent amounts or names.\n"
        f"Placeholders: {names}"
    )


def fill(template: str, values: dict[str, str]) -> str:
    """Replace known placeholders. An unknown one is refused."""
    unknown = [token for token in _TOKEN.findall(template) if token not in values]
    if unknown:
        raise DraftError(f"unknown placeholder {unknown[0]}")
    filled = template
    for name, value in values.items():
        filled = filled.replace("{" + name + "}", value)
    return filled
