from __future__ import annotations

from app.agency_crm.scoring import lead_score


def test_lead_score_bounds_and_stage():
    assert lead_score({"stage": "lost"}) == 0
    mid = lead_score({"stage": "qualified", "value_cents": 150_000, "contact_email": "a@b.c"})
    assert 40 <= mid <= 100
    high = lead_score({"stage": "won", "value_cents": 2_000_000, "repeat_client": True})
    assert high == 100