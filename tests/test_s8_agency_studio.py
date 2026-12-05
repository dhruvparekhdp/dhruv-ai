"""Sprint S8 — Striaworks Agency Studio end-to-end workflow & isolation tests.

Covers the full studio lifecycle over the authenticated HTTP API and durable
store layer:
- Two separate brands (``brand_a`` and ``brand_b``)
- Client onboarding, lead creation + append-only stage history, project,
  assigned task, deliverable, content draft + workflow transition, estimate
  with fractional decimal lines + exact total, KPI + metric entry
- Cross-brand read and write isolation
- Persistence across fresh re-reads
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from agency import content, store, studio
from agency.models import ContentItemStatus, LeadStage
from fastapi.testclient import TestClient


def _create_brand(client: TestClient, name: str, kind: str, slug: str) -> dict[str, Any]:
    resp = client.post(
        "/api/agency/brands",
        json={"name": name, "kind": kind, "slug": slug},
    )
    assert resp.status_code == 201, resp.text
    brand = resp.json()["brand"]
    assert isinstance(brand, dict)
    return brand


def test_s8_agency_studio_e2e_workflow_and_persistence(client: TestClient) -> None:
    """Full Agency Studio workflow on brand_a persists cleanly across re-reads."""
    brand_a = _create_brand(client, "Striaworks", "agency", "striaworks-a")
    brand_b = _create_brand(client, "Other Studio", "agency", "other-studio-b")
    a_id = brand_a["id"]
    b_id = brand_b["id"]

    # 1. Onboard client on brand_a
    client_resp = client.post(
        "/api/agency/clients",
        json={
            "brand_id": a_id,
            "name": "Acme Corp",
            "website": "https://acme.example",
            "notes": "Retainer onboarding",
        },
    )
    assert client_resp.status_code == 201, client_resp.text
    onboarded_client = client_resp.json()["client"]
    client_id = onboarded_client["id"]
    assert onboarded_client["brand_id"] == a_id
    assert onboarded_client["name"] == "Acme Corp"

    # 2. Create lead & advance stage twice (append-only stage history)
    lead_resp = client.post(
        "/api/agency/leads",
        json={
            "brand_id": a_id,
            "title": "Q1 Brand Refresh",
            "source": "referral",
            "value_cents": 250_000,
            "client_id": client_id,
        },
    )
    assert lead_resp.status_code == 201, lead_resp.text
    lead = lead_resp.json()["lead"]
    lead_id = lead["id"]
    assert lead["stage"] == LeadStage.NEW.value

    stage_1 = client.post(
        f"/api/agency/leads/{lead_id}/stage",
        json={"brand_id": a_id, "stage": "qualified", "note": "Discovery call complete"},
    )
    assert stage_1.status_code == 200, stage_1.text
    assert stage_1.json()["lead"]["stage"] == LeadStage.QUALIFIED.value

    stage_2 = client.post(
        f"/api/agency/leads/{lead_id}/stage",
        json={"brand_id": a_id, "stage": "proposal", "note": "Sent proposal deck"},
    )
    assert stage_2.status_code == 200, stage_2.text
    assert stage_2.json()["lead"]["stage"] == LeadStage.PROPOSAL.value

    history_resp = client.get(
        f"/api/agency/leads/{lead_id}/history",
        params={"brand_id": a_id},
    )
    assert history_resp.status_code == 200, history_resp.text
    history = history_resp.json()["history"]
    assert [h["to_stage"] for h in history] == ["new", "qualified", "proposal"]
    assert history[0]["from_stage"] in (None, "")
    assert history[0]["note"] == "created"
    assert history[1]["from_stage"] == "new"
    assert history[1]["note"] == "Discovery call complete"
    assert history[2]["from_stage"] == "qualified"
    assert history[2]["note"] == "Sent proposal deck"

    # 3. Create project linked to client
    project_resp = client.post(
        "/api/agency/projects",
        json={
            "brand_id": a_id,
            "name": "Acme Website Relaunch",
            "description": "Design + copy + launch",
            "client_id": client_id,
        },
    )
    assert project_resp.status_code == 201, project_resp.text
    project = project_resp.json()["project"]
    project_id = project["id"]
    assert project["client_id"] == client_id

    # 4. Assign task on project
    task_resp = client.post(
        "/api/agency/tasks",
        json={
            "brand_id": a_id,
            "project_id": project_id,
            "title": "Draft homepage hero copy",
            "assignee": "dhruv",
            "due_on": "2026-12-15",
        },
    )
    assert task_resp.status_code == 201, task_resp.text
    task = task_resp.json()["task"]
    task_id = task["id"]
    assert task["assignee"] == "dhruv"
    assert task["project_id"] == project_id

    # 5. Create deliverable linked to project & task
    deliv_resp = client.post(
        "/api/agency/deliverables",
        json={
            "brand_id": a_id,
            "project_id": project_id,
            "task_id": task_id,
            "title": "Homepage Copy v1",
            "due_on": "2026-12-18",
        },
    )
    assert deliv_resp.status_code == 201, deliv_resp.text
    deliverable = deliv_resp.json()["deliverable"]
    assert deliverable["project_id"] == project_id
    assert deliverable["task_id"] == task_id

    # 6. Draft content & transition status
    item_resp = client.post(
        "/api/agency/content/items",
        json={
            "brand_id": a_id,
            "title": "Acme Launch Post",
            "author": "dhruv",
            "body": "We are launching the refreshed Acme site.",
        },
    )
    assert item_resp.status_code == 201, item_resp.text
    item = item_resp.json()["item"]
    item_id = item["id"]
    assert item["status"] == ContentItemStatus.IDEA.value

    # Walk the forward chain: idea -> research -> brief -> outline -> draft -> creative_brief -> review
    for status, note in (
        ("research", "Research notes"),
        ("brief", "Brief drafted"),
        ("outline", "Outline ready"),
        ("draft", "First draft"),
        ("creative_brief", "Adding brief"),
        ("review", "Ready for review"),
    ):
        moved = client.post(
            f"/api/agency/content/items/{item_id}/transition",
            params={"brand_id": a_id},
            json={"status": status, "author": "dhruv", "note": note},
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["item"]["status"] == status

    # 7. Create estimate with lines & verify exact Decimal total
    est_resp = client.post(
        "/api/agency/estimates",
        json={
            "brand_id": a_id,
            "title": "Acme Q1 Retainer",
            "currency": "INR",
            "client_id": client_id,
            "project_id": project_id,
        },
    )
    assert est_resp.status_code == 201, est_resp.text
    estimate_id = est_resp.json()["estimate"]["id"]

    lines = [
        ("Brand Strategy", "1.5", 10_000),   # 15_000
        ("Copywriting", "2.25", 4_000),      #  9_000
        ("QA & Polish", "0.5", 3_333),       #  1_666.5 -> int(Decimal) = 25_666.5 -> 25_666
    ]
    for desc, qty, price in lines:
        line_resp = client.post(
            f"/api/agency/estimates/{estimate_id}/lines",
            json={
                "brand_id": a_id,
                "description": desc,
                "quantity": qty,
                "unit_price_cents": price,
            },
        )
        assert line_resp.status_code == 201, line_resp.text

    expected_decimal = sum(
        (Decimal(qty) * Decimal(price) for _, qty, price in lines),
        Decimal("0"),
    )
    expected_cents = int(expected_decimal)

    total_resp = client.get(
        f"/api/agency/estimates/{estimate_id}/total",
        params={"brand_id": a_id},
    )
    assert total_resp.status_code == 200, total_resp.text
    assert total_resp.json()["total_cents"] == expected_cents

    # 8. Create KPI & record metric entry
    kpi_resp = client.post(
        "/api/agency/kpis",
        json={"brand_id": a_id, "name": "Qualified Leads", "unit": "count"},
    )
    assert kpi_resp.status_code == 201, kpi_resp.text
    kpi_id = kpi_resp.json()["kpi"]["id"]

    metric_resp = client.post(
        f"/api/agency/kpis/{kpi_id}/metrics",
        json={"brand_id": a_id, "value": "12", "recorded_on": "2026-12-04"},
    )
    assert metric_resp.status_code == 201, metric_resp.text
    assert metric_resp.json()["metric"]["value"] == 12.0

    # 9. Verify persistence across fresh re-reads (API + store layer)
    assert client.get(f"/api/agency/clients/{client_id}", params={"brand_id": a_id}).status_code == 200
    assert len(client.get("/api/agency/leads", params={"brand_id": a_id}).json()["leads"]) == 1
    assert len(client.get("/api/agency/projects", params={"brand_id": a_id}).json()["projects"]) == 1
    assert len(
        client.get("/api/agency/tasks", params={"brand_id": a_id, "project_id": project_id}).json()["tasks"]
    ) == 1
    assert len(studio.list_deliverables(a_id, project_id)) == 1
    reread_item = content.get_item(a_id, item_id)
    assert reread_item is not None
    assert reread_item.status is ContentItemStatus.REVIEW
    assert studio.estimate_total_cents(a_id, estimate_id) == expected_cents
    metrics = studio.list_metrics(a_id, kpi_id)
    assert len(metrics) == 1
    assert metrics[0].value == 12.0

    # Quick sanity check that brand_b exists and is still empty
    assert store.get_brand(b_id) is not None
    assert store.list_clients(b_id) == []


def test_s8_cross_brand_read_and_write_isolation(client: TestClient) -> None:
    """brand_b cannot read or mutate any record belonging to brand_a."""
    brand_a = _create_brand(client, "Striaworks Iso", "agency", "striaworks-iso-a")
    brand_b = _create_brand(client, "Rival Iso", "agency", "rival-iso-b")
    a_id = brand_a["id"]
    b_id = brand_b["id"]

    # Seed records on brand_a
    client_id = client.post(
        "/api/agency/clients",
        json={"brand_id": a_id, "name": "Secret Client"},
    ).json()["client"]["id"]
    lead_id = client.post(
        "/api/agency/leads",
        json={"brand_id": a_id, "title": "Secret Deal", "client_id": client_id},
    ).json()["lead"]["id"]
    project_id = client.post(
        "/api/agency/projects",
        json={"brand_id": a_id, "name": "Secret Project", "client_id": client_id},
    ).json()["project"]["id"]
    task_id = client.post(
        "/api/agency/tasks",
        json={"brand_id": a_id, "project_id": project_id, "title": "Secret Task"},
    ).json()["task"]["id"]
    client.post(
        "/api/agency/deliverables",
        json={"brand_id": a_id, "project_id": project_id, "task_id": task_id, "title": "Secret Deliverable"},
    )
    item_id = client.post(
        "/api/agency/content/items",
        json={"brand_id": a_id, "title": "Secret Post", "author": "dhruv", "body": "Draft body"},
    ).json()["item"]["id"]
    estimate_id = client.post(
        "/api/agency/estimates",
        json={"brand_id": a_id, "title": "Secret Quote", "client_id": client_id, "project_id": project_id},
    ).json()["estimate"]["id"]
    client.post(
        f"/api/agency/estimates/{estimate_id}/lines",
        json={"brand_id": a_id, "description": "Work", "quantity": "1", "unit_price_cents": 5000},
    )
    kpi_id = client.post(
        "/api/agency/kpis",
        json={"brand_id": a_id, "name": "Secret KPI", "unit": "count"},
    ).json()["kpi"]["id"]
    client.post(
        f"/api/agency/kpis/{kpi_id}/metrics",
        json={"brand_id": a_id, "value": "42", "recorded_on": "2026-12-04"},
    )

    # --- Cross-brand READ isolation ---
    assert client.get("/api/agency/clients", params={"brand_id": b_id}).json()["clients"] == []
    assert client.get(f"/api/agency/clients/{client_id}", params={"brand_id": b_id}).status_code == 404
    assert client.get("/api/agency/leads", params={"brand_id": b_id}).json()["leads"] == []
    assert client.get(f"/api/agency/leads/{lead_id}/history", params={"brand_id": b_id}).json()["history"] == []
    assert client.get("/api/agency/projects", params={"brand_id": b_id}).json()["projects"] == []
    assert client.get("/api/agency/tasks", params={"brand_id": b_id, "project_id": project_id}).json()["tasks"] == []
    assert studio.list_deliverables(b_id, project_id) == []
    assert client.get("/api/agency/content/items", params={"brand_id": b_id}).json()["items"] == []
    assert client.get(f"/api/agency/content/items/{item_id}", params={"brand_id": b_id}).status_code == 404
    assert client.get(f"/api/agency/estimates/{estimate_id}/total", params={"brand_id": b_id}).status_code == 404
    assert studio.list_metrics(b_id, kpi_id) == []

    # --- Cross-brand WRITE isolation ---
    assert (
        client.patch(
            f"/api/agency/clients/{client_id}",
            params={"brand_id": b_id},
            json={"name": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/agency/clients/{client_id}", params={"brand_id": b_id}).status_code == 404
    assert (
        client.post(
            f"/api/agency/leads/{lead_id}/stage",
            json={"brand_id": b_id, "stage": "lost", "note": "sabotage"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/agency/projects",
            json={"brand_id": b_id, "name": "Cross-brand project", "client_id": client_id},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/agency/tasks",
            json={"brand_id": b_id, "project_id": project_id, "title": "Cross-brand task"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/agency/deliverables",
            json={"brand_id": b_id, "project_id": project_id, "title": "Cross-brand deliverable"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/agency/content/items/{item_id}/transition",
            params={"brand_id": b_id},
            json={"status": "archived", "author": "mallory"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/agency/estimates/{estimate_id}/lines",
            json={"brand_id": b_id, "description": "Injected", "quantity": "1", "unit_price_cents": 999_999},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/agency/kpis/{kpi_id}/metrics",
            json={"brand_id": b_id, "value": "999", "recorded_on": "2026-12-04"},
        ).status_code
        == 400
    )

    # Confirm brand_a records were completely untouched
    assert store.get_client(a_id, client_id).name == "Secret Client"  # type: ignore[union-attr]
    assert studio.list_lead_history(a_id, lead_id)[-1].to_stage is LeadStage.NEW
    assert content.get_item(a_id, item_id).status is ContentItemStatus.IDEA  # type: ignore[union-attr]
    assert studio.estimate_total_cents(a_id, estimate_id) == 5000
    assert [m.value for m in studio.list_metrics(a_id, kpi_id)] == [42.0]
