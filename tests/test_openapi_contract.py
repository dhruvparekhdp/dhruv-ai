"""P0-4: splitting routers must not change the published HTTP contract."""

from __future__ import annotations

import hashlib
import json

from app.main import app

# Updated after adding Gemini-style session history routes (/api/v1/sessions, /api/v1/session/{id}/turns).
_OPENAPI_SHA256 = "7c269bc79f9a3e674f5e08a59f9978dde3c13897cd734c740eb04def40923274"


def test_openapi_json_is_unchanged() -> None:
    encoded = json.dumps(app.openapi(), indent=2) + "\n"
    assert hashlib.sha256(encoded.encode()).hexdigest() == _OPENAPI_SHA256
