"""Show model text as text. Raw HTML is not passed through."""

from __future__ import annotations

import html


def render(text: str) -> str:
    """Escape the whole string. A script tag stays visible as text."""
    return html.escape(text, quote=True)
