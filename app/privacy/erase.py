"""Preview a delete, then remove matching rows. The audit line has no content."""

from __future__ import annotations

import json
from typing import Any


class EraseError(ValueError):
    """The delete was not confirmed."""


def preview(stores: dict[str, list[dict[str, Any]]], match: str) -> list[dict[str, str]]:
    """Locations that contain the match. The preview does not include the row body."""
    needle = match.strip()
    if not needle:
        return []
    hits: list[dict[str, str]] = []
    for store, rows in stores.items():
        for index, row in enumerate(rows):
            if needle in json.dumps(row):
                hits.append({"store": store, "index": str(index)})
    return hits


def apply(
    stores: dict[str, list[dict[str, Any]]],
    match: str,
    *,
    confirmation: str,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, int]]:
    """Delete matching rows after the confirmation word. The audit is counts only."""
    if confirmation != "delete":
        raise EraseError("type delete to confirm")
    hits = preview(stores, match)
    drop = {(hit["store"], int(hit["index"])) for hit in hits}
    kept: dict[str, list[dict[str, Any]]] = {}
    for store, rows in stores.items():
        kept[store] = [row for index, row in enumerate(rows) if (store, index) not in drop]
    audit = {"removed": len(hits)}
    return kept, audit
