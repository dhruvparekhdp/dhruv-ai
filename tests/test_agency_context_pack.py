from __future__ import annotations

from app.brain.agency_context import agency_context_pack


def test_agency_context_pack_placeholders():
    pack = agency_context_pack("brand_demo")
    assert pack["brand_id"] == "brand_demo"
    assert pack["voice"]["status"] == "placeholder"
    assert pack["gaps"]["status"] == "placeholder"
    assert agency_context_pack("")["status"] == "unavailable"