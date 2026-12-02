"""A claim is supported only when the source text contains it."""

from __future__ import annotations


def verify(claim: str, sources: list[str]) -> dict[str, str]:
    needle = claim.strip().lower()
    if not needle:
        return {"status": "unsupported", "detail": "the claim is empty"}
    haystack = "\n".join(sources).lower()
    if needle in haystack:
        return {"status": "supported"}
    return {"status": "unsupported", "detail": "the claim is not in the sources"}
