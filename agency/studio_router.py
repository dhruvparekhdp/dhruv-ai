"""Routes for the studio entities. The parent router supplies the passcode gate."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from agency import studio
from agency.models import AgencyError

router = APIRouter()


class ProjectBody(BaseModel):
    brand_id: str
    name: str
    description: str = ""
    client_id: str | None = None


class TaskBody(BaseModel):
    brand_id: str
    project_id: str
    title: str
    assignee: str = ""
    due_on: str | None = None


class DeliverableBody(BaseModel):
    brand_id: str
    project_id: str
    title: str
    task_id: str | None = None
    due_on: str | None = None


class LeadBody(BaseModel):
    brand_id: str
    title: str
    source: str = ""
    value_cents: int | None = None
    client_id: str | None = None


class StageBody(BaseModel):
    brand_id: str
    stage: str
    note: str = ""


class NamedBody(BaseModel):
    brand_id: str
    name: str
    objective: str = ""
    body: str = ""
    kind: str = "other"


class IdeaBody(BaseModel):
    brand_id: str
    title: str
    body: str = ""


class ServiceBody(BaseModel):
    brand_id: str
    name: str
    unit_price_cents: int = 0
    unit: str = "item"


class EstimateBody(BaseModel):
    brand_id: str
    title: str
    currency: str = "INR"
    client_id: str | None = None
    project_id: str | None = None


class LineBody(BaseModel):
    brand_id: str
    description: str
    quantity: str = "1"
    unit_price_cents: int = 0


class KpiBody(BaseModel):
    brand_id: str
    name: str
    unit: str = ""
    campaign_id: str | None = None


class MetricBody(BaseModel):
    brand_id: str
    value: str
    recorded_on: str


class CompetitorBody(BaseModel):
    brand_id: str
    name: str
    website: str = ""


class NoteBody(BaseModel):
    brand_id: str
    title: str
    body: str = ""
    source_url: str = ""
    competitor_id: str | None = None


def _call(fn: Any) -> Any:
    try:
        return fn()
    except AgencyError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


@router.post("/projects", status_code=status.HTTP_201_CREATED)
async def create_project(body: ProjectBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_project(
            body.brand_id, body.name, description=body.description, client_id=body.client_id
        )
    )
    return {"status": "success", "project": row.to_dict()}


@router.get("/projects")
async def list_projects(brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_projects(brand_id))
    return {"status": "success", "projects": [row.to_dict() for row in rows]}


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def create_task(body: TaskBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_task(
            body.brand_id, body.project_id, body.title, assignee=body.assignee, due_on=body.due_on
        )
    )
    return {"status": "success", "task": row.to_dict()}


@router.get("/tasks")
async def list_tasks(brand_id: str = Query(min_length=1), project_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_tasks(brand_id, project_id))
    return {"status": "success", "tasks": [row.to_dict() for row in rows]}


@router.post("/deliverables", status_code=status.HTTP_201_CREATED)
async def create_deliverable(body: DeliverableBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_deliverable(
            body.brand_id, body.project_id, body.title, task_id=body.task_id, due_on=body.due_on
        )
    )
    return {"status": "success", "deliverable": row.to_dict()}


@router.post("/leads", status_code=status.HTTP_201_CREATED)
async def create_lead(body: LeadBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_lead(
            body.brand_id, body.title, source=body.source, value_cents=body.value_cents, client_id=body.client_id
        )
    )
    return {"status": "success", "lead": row.to_dict()}


@router.get("/leads")
async def list_leads(brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_leads(brand_id))
    return {"status": "success", "leads": [row.to_dict() for row in rows]}


@router.post("/leads/{lead_id}/stage")
async def set_stage(lead_id: str, body: StageBody) -> dict[str, Any]:
    row = _call(lambda: studio.set_lead_stage(body.brand_id, lead_id, body.stage, note=body.note))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown lead.")
    return {"status": "success", "lead": row.to_dict()}


@router.get("/leads/{lead_id}/history")
async def lead_history(lead_id: str, brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_lead_history(brand_id, lead_id))
    return {"status": "success", "history": [row.to_dict() for row in rows]}


@router.post("/campaigns", status_code=status.HTTP_201_CREATED)
async def create_campaign(body: NamedBody) -> dict[str, Any]:
    row = _call(lambda: studio.create_campaign(body.brand_id, body.name, objective=body.objective))
    return {"status": "success", "campaign": row.to_dict()}


@router.get("/campaigns")
async def list_campaigns(brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_campaigns(brand_id))
    return {"status": "success", "campaigns": [row.to_dict() for row in rows]}


@router.post("/content/ideas", status_code=status.HTTP_201_CREATED)
async def create_idea(body: IdeaBody) -> dict[str, Any]:
    row = _call(lambda: studio.create_idea(body.brand_id, body.title, body=body.body))
    return {"status": "success", "idea": row.to_dict()}


@router.get("/content/ideas")
async def list_ideas(brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_ideas(brand_id))
    return {"status": "success", "ideas": [row.to_dict() for row in rows]}


@router.post("/templates", status_code=status.HTTP_201_CREATED)
async def create_template(body: NamedBody) -> dict[str, Any]:
    row = _call(lambda: studio.create_template(body.brand_id, body.name, kind=body.kind, body=body.body))
    return {"status": "success", "template": row.to_dict()}


@router.get("/templates")
async def list_brand_templates(brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_templates(brand_id))
    return {"status": "success", "templates": [row.to_dict() for row in rows]}


@router.post("/service-templates", status_code=status.HTTP_201_CREATED)
async def create_service(body: ServiceBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_service_template(
            body.brand_id, body.name, unit_price_cents=body.unit_price_cents, unit=body.unit
        )
    )
    return {"status": "success", "service_template": row.to_dict()}


@router.post("/estimates", status_code=status.HTTP_201_CREATED)
async def create_estimate(body: EstimateBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_estimate(
            body.brand_id, body.title, currency=body.currency, client_id=body.client_id, project_id=body.project_id
        )
    )
    return {"status": "success", "estimate": row.to_dict()}


@router.post("/estimates/{estimate_id}/lines", status_code=status.HTTP_201_CREATED)
async def add_line(estimate_id: str, body: LineBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.add_estimate_line(
            body.brand_id,
            estimate_id,
            body.description,
            quantity=body.quantity,
            unit_price_cents=body.unit_price_cents,
        )
    )
    return {"status": "success", "line": row.to_dict()}


@router.get("/estimates/{estimate_id}/total")
async def estimate_total(estimate_id: str, brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    total = _call(lambda: studio.estimate_total_cents(brand_id, estimate_id))
    if total is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown estimate.")
    return {"status": "success", "total_cents": total}


@router.post("/kpis", status_code=status.HTTP_201_CREATED)
async def create_kpi(body: KpiBody) -> dict[str, Any]:
    row = _call(lambda: studio.create_kpi(body.brand_id, body.name, unit=body.unit, campaign_id=body.campaign_id))
    return {"status": "success", "kpi": row.to_dict()}


@router.post("/kpis/{kpi_id}/metrics", status_code=status.HTTP_201_CREATED)
async def record_metric(kpi_id: str, body: MetricBody) -> dict[str, Any]:
    row = _call(lambda: studio.record_metric(body.brand_id, kpi_id, value=body.value, recorded_on=body.recorded_on))
    return {"status": "success", "metric": row.to_dict()}


@router.post("/competitors", status_code=status.HTTP_201_CREATED)
async def create_competitor(body: CompetitorBody) -> dict[str, Any]:
    row = _call(lambda: studio.create_competitor(body.brand_id, body.name, website=body.website))
    return {"status": "success", "competitor": row.to_dict()}


@router.get("/competitors")
async def list_competitors(brand_id: str = Query(min_length=1)) -> dict[str, Any]:
    rows = _call(lambda: studio.list_competitors(brand_id))
    return {"status": "success", "competitors": [row.to_dict() for row in rows]}


@router.post("/research-notes", status_code=status.HTTP_201_CREATED)
async def create_note(body: NoteBody) -> dict[str, Any]:
    row = _call(
        lambda: studio.create_research_note(
            body.brand_id,
            body.title,
            body=body.body,
            source_url=body.source_url,
            competitor_id=body.competitor_id,
        )
    )
    return {"status": "success", "note": row.to_dict()}
