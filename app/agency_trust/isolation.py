"""Per-brand in-memory buckets — never share keys across brands."""

from __future__ import annotations

from typing import Any

_brand_buckets: dict[str, dict[str, Any]] = {}


class BrandScopeError(ValueError):
    """Brand id missing or invalid."""


def reset_brand_storage() -> None:
    _brand_buckets.clear()


def assert_brand_scope(brand_id: str, bucket_key: str) -> dict[str, Any]:
    """Return a dict scoped to one brand and logical bucket."""
    brand = (brand_id or "").strip()
    key = (bucket_key or "").strip()
    if not brand:
        raise BrandScopeError("brand_id required")
    if not key:
        raise BrandScopeError("bucket_key required")
    outer = _brand_buckets.setdefault(brand, {})
    return outer.setdefault(key, {})


def brand_storage() -> dict[str, dict[str, Any]]:
    """Test helper — inspect isolation structure."""
    return _brand_buckets