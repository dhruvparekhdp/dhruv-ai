from __future__ import annotations

import pytest

from app.media.store import MediaStoreError, get_asset, register_asset


def test_register_dedupes_by_sha256(env, tmp_path, monkeypatch):
    root = tmp_path / "media"
    monkeypatch.setenv("JARVIS_MEDIA_ROOT", str(root))
    payload = b"fixture-image-bytes"
    first = register_asset("brand_a", payload, mime="image/png")
    second = register_asset("brand_a", payload, mime="image/png")
    assert first["asset_id"] == second["asset_id"]
    assert first["deduped"] is False
    assert second["deduped"] is True
    meta = get_asset(first["asset_id"])
    assert meta is not None
    assert meta["sha256"] == first["sha256"]


def test_sha256_cannot_cross_brands(env, tmp_path, monkeypatch):
    root = tmp_path / "media"
    monkeypatch.setenv("JARVIS_MEDIA_ROOT", str(root))
    payload = b"shared-hash"
    register_asset("brand_a", payload)
    with pytest.raises(MediaStoreError):
        register_asset("brand_b", payload)