"""Rule tags for text that must not go to a public provider or an unconsented export."""

from __future__ import annotations

from app.continuity.candidates import category


def tags(text: str) -> list[str]:
    found = category(text)
    return [] if found is None else [found]


def allowed_for_provider(text: str, *, provider_privacy: str) -> bool:
    return not (provider_privacy == "public-only" and tags(text))


def allowed_in_export(text: str, *, consented: bool) -> bool:
    return not (tags(text) and not consented)
