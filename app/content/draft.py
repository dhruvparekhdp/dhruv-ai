"""A content draft stays unpublished until a person posts it."""

from __future__ import annotations


def draft(text: str) -> dict[str, str]:
    body = text.strip()
    if not body:
        raise ValueError("a draft needs text")
    return {"status": "unpublished", "text": body}
