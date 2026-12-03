"""P0-4: splitting routers must not change the published HTTP contract."""

from __future__ import annotations

import hashlib
import json

from app.main import app

# Canonical dump taken from app.main before the router split. json.dumps
# keeps insertion order, which is the order FastAPI registers paths.
_OPENAPI_SHA256 = "7852ea96bd1a7b95b83837d8f133e7e75fb2da9902990dd30862996cb8cf13dc"


def test_openapi_json_is_unchanged() -> None:
    encoded = json.dumps(app.openapi(), indent=2) + "\n"
    assert hashlib.sha256(encoded.encode()).hexdigest() == _OPENAPI_SHA256
