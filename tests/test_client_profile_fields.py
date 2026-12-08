from __future__ import annotations

from agency import migrate, store


def test_client_industry_and_timezone_round_trip(env):
    migrate.migrate_up()
    brand = store.create_brand("Ops", "agency", slug="ops-profile")
    client = store.create_client(
        brand.id,
        "Acme",
        industry="SaaS",
        timezone="Asia/Kolkata",
    )
    assert client.industry == "SaaS"
    assert client.timezone == "Asia/Kolkata"
    updated = store.update_client(brand.id, client.id, industry="Fintech")
    assert updated is not None
    assert updated.industry == "Fintech"