from __future__ import annotations

import random

import pytest

from app.agency_trust.isolation import BrandScopeError, assert_brand_scope, reset_brand_storage


def test_two_brands_do_not_share_bucket_keys():
    reset_brand_storage()
    a = assert_brand_scope("brand_alpha", "drafts")
    b = assert_brand_scope("brand_beta", "drafts")
    a["token"] = "alpha-only"
    b["token"] = "beta-only"
    assert a["token"] != b["token"]
    again = assert_brand_scope("brand_alpha", "drafts")
    assert again["token"] == "alpha-only"


def test_brand_scope_requires_ids():
    reset_brand_storage()
    with pytest.raises(BrandScopeError):
        assert_brand_scope("", "x")


def test_fuzz_brand_buckets_stay_isolated():
    reset_brand_storage()
    rng = random.Random(58)
    brands = [f"brand_{i}" for i in range(8)]
    for _ in range(200):
        brand = rng.choice(brands)
        key = f"bucket_{rng.randint(0, 5)}"
        bucket = assert_brand_scope(brand, key)
        bucket[brand] = brand
        for other in brands:
            if other == brand:
                continue
            other_bucket = assert_brand_scope(other, key)
            assert brand not in other_bucket or other_bucket.get(brand) != brand