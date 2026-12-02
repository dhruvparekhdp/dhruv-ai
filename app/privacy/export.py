"""A data export the owner can read. Provider keys never enter the archive."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any


class ExportError(ValueError):
    """The export would have included a secret."""


_SECRET_MARKERS = ("secret", "api_key", "token", "password", "passcode")
_BLOCKED_STORES = {"provider_secrets", "provider_keys"}


def export_archive(destination: Path, stores: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Write one JSON file per store. A secret-shaped column refuses the whole export."""
    names: list[str] = []
    for store, rows in stores.items():
        if store in _BLOCKED_STORES:
            raise ExportError(f"{store} is not part of the export")
        for row in rows:
            for key in row:
                lowered = key.lower()
                if any(marker in lowered for marker in _SECRET_MARKERS):
                    raise ExportError(f"{store}.{key} looks like a secret")
        names.append(f"{store}.json")
    with zipfile.ZipFile(destination, "w") as archive:
        for store, rows in stores.items():
            archive.writestr(f"{store}.json", json.dumps(rows, sort_keys=True))
    return names
