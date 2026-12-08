"""P0-4: splitting routers must not change the published HTTP contract."""

from __future__ import annotations

import hashlib
import json

from app.main import app

# Canonical dump taken from app.main before the router split. json.dumps
# keeps insertion order, which is the order FastAPI registers paths.
_OPENAPI_SHA256 = "e955d766b877f45ed12be862c64d39d976d26e1c4974f6f6324759b652a4ff89"


def test_openapi_json_is_unchanged() -> None:
    encoded = json.dumps(app.openapi(), indent=2) + "\n"
    assert hashlib.sha256(encoded.encode()).hexdigest() == _OPENAPI_SHA256
