"""Brand-scoped stores for the studio entities that were schema-only."""

from __future__ import annotations

import pytest
from agency import migrate, store, studio
from agency.models import AgencyError, Brand, LeadStage


@pytest.fixture
def db(env: object) -> object:
    del env
    migrate.migrate_up()
    return store


def _brands(db: object) -> tuple[Brand, Brand]:
    del db
    personal = store.create_brand("Personal", "personal", slug="personal")
    other = store.create_brand("Other", "agency", slug="other")
    return personal, other


def test_projects_tasks_and_deliverables_stay_in_the_brand(db: object) -> None:
    assert db is not None
    personal, other = _brands(db)
    project = studio.create_project(personal.id, "Site")
    task = studio.create_task(personal.id, project.id, "Write the brief", due_on="2026-12-02")
    studio.create_deliverable(personal.id, project.id, "Homepage", task_id=task.id)
    assert studio.list_projects(other.id) == []
    assert studio.get_project(other.id, project.id) is None
    assert studio.list_tasks(other.id, project.id) == []
    assert studio.list_deliverables(other.id, project.id) == []


def test_a_client_from_another_brand_cannot_own_the_project(db: object) -> None:
    assert db is not None
    personal, other = _brands(db)
    client = store.create_client(other.id, "Acme")
    with pytest.raises(AgencyError):
        studio.create_project(personal.id, "Site", client_id=client.id)


def test_lead_stage_history_is_appended(db: object) -> None:
    assert db is not None
    personal, _other = _brands(db)
    lead = studio.create_lead(personal.id, "Homepage redesign", value_cents=150000)
    updated = studio.set_lead_stage(personal.id, lead.id, "qualified", note="ready")
    assert updated is not None
    assert updated.stage is LeadStage.QUALIFIED
    history = studio.list_lead_history(personal.id, lead.id)
    assert [item.to_stage for item in history] == [LeadStage.NEW, LeadStage.QUALIFIED]
    assert history[0].note == "created"
    assert history[1].from_stage == "new"
    assert studio.list_leads(_other.id) == []


def test_estimate_total_is_a_decimal_sum(db: object) -> None:
    assert db is not None
    personal, _other = _brands(db)
    estimate = studio.create_estimate(personal.id, "Retainer")
    studio.add_estimate_line(personal.id, estimate.id, "Design", quantity="1.5", unit_price_cents=100)
    studio.add_estimate_line(personal.id, estimate.id, "Copy", quantity="2", unit_price_cents=50)
    assert studio.estimate_total_cents(personal.id, estimate.id) == 250
    assert studio.estimate_total_cents(_other.id, estimate.id) is None


def test_metric_requires_a_value_and_stays_in_the_brand(db: object) -> None:
    assert db is not None
    personal, other = _brands(db)
    kpi = studio.create_kpi(personal.id, "Leads", unit="count")
    with pytest.raises(AgencyError):
        studio.record_metric(personal.id, kpi.id, value="", recorded_on="2026-12-01")
    studio.record_metric(personal.id, kpi.id, value="3", recorded_on="2026-12-01")
    assert len(studio.list_metrics(personal.id, kpi.id)) == 1
    assert studio.list_metrics(other.id, kpi.id) == []


def test_project_route_hides_the_other_brand(client: object) -> None:
    from fastapi.testclient import TestClient

    assert isinstance(client, TestClient)
    personal = client.post("/api/agency/brands", json={"name": "Personal", "kind": "personal"}).json()["brand"]
    other = client.post("/api/agency/brands", json={"name": "Other", "kind": "agency"}).json()["brand"]
    created = client.post("/api/agency/projects", json={"brand_id": personal["id"], "name": "Site"})
    assert created.status_code == 201
    hidden = client.get("/api/agency/projects", params={"brand_id": other["id"]})
    assert hidden.status_code == 200
    assert hidden.json()["projects"] == []
    visible = client.get("/api/agency/projects", params={"brand_id": personal["id"]})
    assert visible.json()["projects"][0]["name"] == "Site"
