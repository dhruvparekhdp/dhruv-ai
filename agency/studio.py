"""Stores for the agency entities that were schema-only.

Every read and write goes through ``BrandScope``. A stage change appends
history and never rewrites it. Estimate totals are decimals. A metric is
stored only when a value is supplied. Nothing here publishes, invoices, or
moves money.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from agency.db import agency_conn
from agency.models import (
    BODY_MAX,
    NAME_MAX,
    NOTES_MAX,
    TITLE_MAX,
    URL_MAX,
    AgencyError,
    Campaign,
    CampaignStatus,
    Competitor,
    ContentIdea,
    ContentIdeaStatus,
    Deliverable,
    DeliverableStatus,
    Estimate,
    EstimateLine,
    EstimateStatus,
    KPIDefinition,
    Lead,
    LeadStage,
    LeadStageHistory,
    MetricEntry,
    Project,
    ProjectStatus,
    ResearchNote,
    ServiceTemplate,
    Task,
    TaskStatus,
    Template,
    TemplateKind,
    new_id,
)
from agency.scope import BrandScope, lookup

try:
    import psycopg
except ImportError:
    _INTEGRITY: tuple[type[BaseException], ...] = (sqlite3.IntegrityError,)
else:
    _INTEGRITY = (sqlite3.IntegrityError, psycopg.IntegrityError)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _parse_ts(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(str(value).replace(" ", "T"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _text(value: Any, field: str, max_len: int, *, required: bool) -> str:
    text = str(value or "").strip()
    if required and not text:
        raise AgencyError(f"{field} is required.")
    if len(text) > max_len:
        raise AgencyError(f"{field} must be at most {max_len} characters.")
    return text


def _enum[E: Enum](value: Any, enum_cls: type[E], field: str) -> E:
    if isinstance(value, enum_cls):
        return value
    try:
        return enum_cls(str(value).strip().lower())
    except ValueError as exc:
        known = ", ".join(item.value for item in enum_cls)
        raise AgencyError(f"Unknown {field} '{value}'. Known: {known}") from exc


def _owned(conn: Any, brand_id: str, table: str, record_id: str | None, field: str) -> str | None:
    if record_id is None or str(record_id).strip() == "":
        return None
    row = lookup(conn, table, str(record_id).strip())
    if row is None or row["brand_id"] != brand_id:
        raise AgencyError(f"Unknown {field}.")
    return str(record_id).strip()


def _optional_day(value: str | date | None) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    return _text(value, "date", 10, required=True)


def create_project(
    brand_id: str,
    name: str,
    *,
    description: str = "",
    client_id: str | None = None,
    status: str | ProjectStatus = ProjectStatus.DRAFT,
) -> Project:
    label = _enum(status, ProjectStatus, "status")
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            client = _owned(conn, scope.brand_id, "agy_clients", client_id, "client_id")
            row = _insert(
                scope,
                "agy_projects",
                "prj",
                {
                    "name": _text(name, "name", NAME_MAX, required=True),
                    "status": label.value,
                    "description": _text(description, "description", NOTES_MAX, required=False),
                    "client_id": client,
                    "starts_on": None,
                    "ends_on": None,
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("project could not be stored") from exc
    return _project(row)


def list_projects(brand_id: str) -> list[Project]:
    with agency_conn() as conn:
        rows = BrandScope(conn, brand_id).select("agy_projects", order="created_at DESC")
    return [_project(row) for row in rows]


def get_project(brand_id: str, project_id: str) -> Project | None:
    with agency_conn() as conn:
        row = BrandScope(conn, brand_id).get("agy_projects", project_id)
    return _project(row) if row else None


def create_task(
    brand_id: str,
    project_id: str,
    title: str,
    *,
    assignee: str = "",
    due_on: str | date | None = None,
) -> Task:
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            project = _owned(conn, scope.brand_id, "agy_projects", project_id, "project_id")
            if project is None:
                raise AgencyError("project_id is required.")
            row = _insert(
                scope,
                "agy_tasks",
                "tsk",
                {
                    "project_id": project,
                    "title": _text(title, "title", TITLE_MAX, required=True),
                    "status": TaskStatus.TODO.value,
                    "assignee": _text(assignee, "assignee", NAME_MAX, required=False),
                    "due_on": _optional_day(due_on),
                    "notes": "",
                    "sort_order": 0,
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("task could not be stored") from exc
    return _task(row)


def list_tasks(brand_id: str, project_id: str) -> list[Task]:
    with agency_conn() as conn:
        rows = BrandScope(conn, brand_id).select(
            "agy_tasks", where="project_id = ?", params=(project_id,), order="sort_order ASC"
        )
    return [_task(row) for row in rows]


def create_deliverable(
    brand_id: str,
    project_id: str,
    title: str,
    *,
    task_id: str | None = None,
    due_on: str | date | None = None,
) -> Deliverable:
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            project = _owned(conn, scope.brand_id, "agy_projects", project_id, "project_id")
            if project is None:
                raise AgencyError("project_id is required.")
            task = _owned(conn, scope.brand_id, "agy_tasks", task_id, "task_id")
            row = _insert(
                scope,
                "agy_deliverables",
                "dlv",
                {
                    "project_id": project,
                    "task_id": task,
                    "title": _text(title, "title", TITLE_MAX, required=True),
                    "status": DeliverableStatus.PENDING.value,
                    "due_on": _optional_day(due_on),
                    "notes": "",
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("deliverable could not be stored") from exc
    return _deliverable(row)


def list_deliverables(brand_id: str, project_id: str) -> list[Deliverable]:
    with agency_conn() as conn:
        rows = BrandScope(conn, brand_id).select(
            "agy_deliverables", where="project_id = ?", params=(project_id,), order="created_at DESC"
        )
    return [_deliverable(row) for row in rows]


def create_lead(
    brand_id: str,
    title: str,
    *,
    source: str = "",
    value_cents: int | None = None,
    client_id: str | None = None,
) -> Lead:
    if value_cents is not None and int(value_cents) < 0:
        raise AgencyError("value_cents cannot be negative.")
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            client = _owned(conn, scope.brand_id, "agy_clients", client_id, "client_id")
            now = _now()
            record_id = new_id("led")
            scope.insert(
                "agy_leads",
                {
                    "id": record_id,
                    "title": _text(title, "title", TITLE_MAX, required=True),
                    "stage": LeadStage.NEW.value,
                    "source": _text(source, "source", NAME_MAX, required=False),
                    "value_cents": None if value_cents is None else int(value_cents),
                    "notes": "",
                    "client_id": client,
                    "contact_id": None,
                    "created_at": now,
                    "updated_at": now,
                },
            )
            scope.insert(
                "agy_lead_stage_history",
                {
                    "id": new_id("lsh"),
                    "lead_id": record_id,
                    "from_stage": "",
                    "to_stage": LeadStage.NEW.value,
                    "note": "created",
                    "changed_at": now,
                },
            )
            row = scope.get("agy_leads", record_id)
    except _INTEGRITY as exc:
        raise AgencyError("lead could not be stored") from exc
    if row is None:
        raise AgencyError("lead could not be stored")
    return _lead(row)


def list_leads(brand_id: str) -> list[Lead]:
    with agency_conn() as conn:
        rows = BrandScope(conn, brand_id).select("agy_leads", order="created_at DESC")
    return [_lead(row) for row in rows]


def set_lead_stage(brand_id: str, lead_id: str, stage: str | LeadStage, *, note: str = "") -> Lead | None:
    """Append a history row. Existing history is not updated."""
    label = _enum(stage, LeadStage, "stage")
    with agency_conn() as conn:
        scope = BrandScope(conn, brand_id)
        current = scope.get("agy_leads", lead_id)
        if current is None:
            return None
        now = _now()
        scope.insert(
            "agy_lead_stage_history",
            {
                "id": new_id("lsh"),
                "lead_id": lead_id,
                "from_stage": current["stage"],
                "to_stage": label.value,
                "note": _text(note, "note", NOTES_MAX, required=False),
                "changed_at": now,
            },
        )
        scope.update("agy_leads", lead_id, {"stage": label.value, "updated_at": now})
        row = scope.get("agy_leads", lead_id)
    if row is None:
        raise AgencyError("lead could not be stored")
    return _lead(row)


def list_lead_history(brand_id: str, lead_id: str) -> list[LeadStageHistory]:
    with agency_conn() as conn:
        scope = BrandScope(conn, brand_id)
        if scope.get("agy_leads", lead_id) is None:
            return []
        rows = scope.select(
            "agy_lead_stage_history",
            where="lead_id = ?",
            params=(lead_id,),
            order="changed_at ASC",
        )
    return [_history(row) for row in rows]


def create_campaign(brand_id: str, name: str, *, objective: str = "") -> Campaign:
    row = _simple(
        brand_id,
        "agy_campaigns",
        "cmp",
        {
            "name": _text(name, "name", NAME_MAX, required=True),
            "status": CampaignStatus.DRAFT.value,
            "objective": _text(objective, "objective", NOTES_MAX, required=False),
            "starts_on": None,
            "ends_on": None,
            "notes": "",
        },
    )
    return _campaign(row)


def list_campaigns(brand_id: str) -> list[Campaign]:
    return [_campaign(row) for row in _list(brand_id, "agy_campaigns")]


def create_idea(brand_id: str, title: str, *, body: str = "") -> ContentIdea:
    row = _simple(
        brand_id,
        "agy_content_ideas",
        "ida",
        {
            "title": _text(title, "title", TITLE_MAX, required=True),
            "body": _text(body, "body", BODY_MAX, required=False),
            "status": ContentIdeaStatus.CAPTURED.value,
            "source": "",
        },
    )
    return _idea(row)


def list_ideas(brand_id: str) -> list[ContentIdea]:
    return [_idea(row) for row in _list(brand_id, "agy_content_ideas")]


def create_template(
    brand_id: str,
    name: str,
    *,
    kind: str | TemplateKind = TemplateKind.OTHER,
    body: str = "",
) -> Template:
    label = _enum(kind, TemplateKind, "kind")
    row = _simple(
        brand_id,
        "agy_templates",
        "tpl",
        {
            "name": _text(name, "name", NAME_MAX, required=True),
            "kind": label.value,
            "body": _text(body, "body", BODY_MAX, required=False),
        },
    )
    return _template(row)


def list_templates(brand_id: str) -> list[Template]:
    return [_template(row) for row in _list(brand_id, "agy_templates")]


def create_service_template(
    brand_id: str,
    name: str,
    *,
    unit_price_cents: int = 0,
    unit: str = "item",
) -> ServiceTemplate:
    if int(unit_price_cents) < 0:
        raise AgencyError("unit price cannot be negative.")
    row = _simple(
        brand_id,
        "agy_service_templates",
        "svc",
        {
            "name": _text(name, "name", NAME_MAX, required=True),
            "description": "",
            "unit": _text(unit, "unit", 40, required=True),
            "default_unit_price_cents": int(unit_price_cents),
        },
    )
    return _service(row)


def list_service_templates(brand_id: str) -> list[ServiceTemplate]:
    return [_service(row) for row in _list(brand_id, "agy_service_templates")]


def create_estimate(
    brand_id: str,
    title: str,
    *,
    currency: str = "INR",
    client_id: str | None = None,
    project_id: str | None = None,
) -> Estimate:
    code = _text(currency, "currency", 3, required=True).upper()
    if len(code) != 3:
        raise AgencyError("currency must be three letters.")
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            client = _owned(conn, scope.brand_id, "agy_clients", client_id, "client_id")
            project = _owned(conn, scope.brand_id, "agy_projects", project_id, "project_id")
            row = _insert(
                scope,
                "agy_estimates",
                "est",
                {
                    "title": _text(title, "title", TITLE_MAX, required=True),
                    "status": EstimateStatus.DRAFT.value,
                    "currency": code,
                    "client_id": client,
                    "project_id": project,
                    "notes": "",
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("estimate could not be stored") from exc
    return _estimate(row)


def list_estimates(brand_id: str) -> list[Estimate]:
    return [_estimate(row) for row in _list(brand_id, "agy_estimates")]


def add_estimate_line(
    brand_id: str,
    estimate_id: str,
    description: str,
    *,
    quantity: str,
    unit_price_cents: int,
) -> EstimateLine:
    qty = Decimal(str(quantity))
    price = Decimal(int(unit_price_cents))
    if qty <= 0 or price < 0:
        raise AgencyError("quantity must be positive and price cannot be negative.")
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            estimate = _owned(conn, scope.brand_id, "agy_estimates", estimate_id, "estimate_id")
            if estimate is None:
                raise AgencyError("estimate_id is required.")
            row = _insert(
                scope,
                "agy_estimate_lines",
                "eln",
                {
                    "estimate_id": estimate,
                    "service_template_id": None,
                    "description": _text(description, "description", TITLE_MAX, required=True),
                    "quantity": str(qty),
                    "unit_price_cents": int(price),
                    "sort_order": 0,
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("estimate line could not be stored") from exc
    return _line(row)


def estimate_total_cents(brand_id: str, estimate_id: str) -> int | None:
    """Sum of quantity times unit price. There is no GST field on the quote."""
    with agency_conn() as conn:
        scope = BrandScope(conn, brand_id)
        if scope.get("agy_estimates", estimate_id) is None:
            return None
        rows = scope.select("agy_estimate_lines", where="estimate_id = ?", params=(estimate_id,))
    total = Decimal(0)
    for row in rows:
        total += (Decimal(str(row["quantity"])) * Decimal(int(row["unit_price_cents"]))).quantize(Decimal("1"))
    return int(total)


def create_kpi(brand_id: str, name: str, *, unit: str = "", campaign_id: str | None = None) -> KPIDefinition:
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            campaign = _owned(conn, scope.brand_id, "agy_campaigns", campaign_id, "campaign_id")
            row = _insert(
                scope,
                "agy_kpi_definitions",
                "kpi",
                {
                    "name": _text(name, "name", NAME_MAX, required=True),
                    "unit": _text(unit, "unit", 40, required=False),
                    "target_value": None,
                    "campaign_id": campaign,
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("kpi could not be stored") from exc
    return _kpi(row)


def list_kpis(brand_id: str) -> list[KPIDefinition]:
    return [_kpi(row) for row in _list(brand_id, "agy_kpi_definitions")]


def record_metric(
    brand_id: str,
    kpi_id: str,
    *,
    value: str,
    recorded_on: str | date,
) -> MetricEntry:
    """Store the value that was entered. A missing value is refused."""
    if value is None or str(value).strip() == "":
        raise AgencyError("value is required.")
    amount = Decimal(str(value))
    day = _optional_day(recorded_on)
    if day is None:
        raise AgencyError("recorded_on is required.")
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            kpi = _owned(conn, scope.brand_id, "agy_kpi_definitions", kpi_id, "kpi_id")
            if kpi is None:
                raise AgencyError("kpi_id is required.")
            record_id = new_id("met")
            now = _now()
            scope.insert(
                "agy_metric_entries",
                {
                    "id": record_id,
                    "kpi_id": kpi,
                    "campaign_id": None,
                    "value": str(amount),
                    "recorded_on": day,
                    "note": "",
                    "created_at": now,
                },
            )
            row = scope.get("agy_metric_entries", record_id)
    except _INTEGRITY as exc:
        raise AgencyError("metric could not be stored") from exc
    if row is None:
        raise AgencyError("metric could not be stored")
    return _metric(row)


def list_metrics(brand_id: str, kpi_id: str) -> list[MetricEntry]:
    with agency_conn() as conn:
        rows = BrandScope(conn, brand_id).select(
            "agy_metric_entries", where="kpi_id = ?", params=(kpi_id,), order="recorded_on ASC"
        )
    return [_metric(row) for row in rows]


def create_competitor(brand_id: str, name: str, *, website: str = "") -> Competitor:
    row = _simple(
        brand_id,
        "agy_competitors",
        "cmptr",
        {
            "name": _text(name, "name", NAME_MAX, required=True),
            "website": _text(website, "website", URL_MAX, required=False),
            "notes": "",
        },
    )
    return _competitor(row)


def list_competitors(brand_id: str) -> list[Competitor]:
    return [_competitor(row) for row in _list(brand_id, "agy_competitors")]


def create_research_note(
    brand_id: str,
    title: str,
    *,
    body: str = "",
    source_url: str = "",
    competitor_id: str | None = None,
) -> ResearchNote:
    try:
        with agency_conn() as conn:
            scope = BrandScope(conn, brand_id)
            competitor = _owned(conn, scope.brand_id, "agy_competitors", competitor_id, "competitor_id")
            row = _insert(
                scope,
                "agy_research_notes",
                "rsn",
                {
                    "title": _text(title, "title", TITLE_MAX, required=True),
                    "body": _text(body, "body", BODY_MAX, required=False),
                    "source_url": _text(source_url, "source_url", URL_MAX, required=False),
                    "competitor_id": competitor,
                },
            )
    except _INTEGRITY as exc:
        raise AgencyError("research note could not be stored") from exc
    return _note(row)


def list_research_notes(brand_id: str) -> list[ResearchNote]:
    return [_note(row) for row in _list(brand_id, "agy_research_notes")]


def _simple(brand_id: str, table: str, prefix: str, values: dict[str, Any]) -> dict[str, Any]:
    try:
        with agency_conn() as conn:
            return _insert(BrandScope(conn, brand_id), table, prefix, values)
    except _INTEGRITY as exc:
        raise AgencyError(f"{table} could not be stored") from exc


def _insert(scope: BrandScope, table: str, prefix: str, values: dict[str, Any]) -> dict[str, Any]:
    record_id = new_id(prefix)
    now = _now()
    payload = dict(values)
    payload["id"] = record_id
    payload["created_at"] = now
    if "updated_at" not in payload and table != "agy_metric_entries" and table != "agy_lead_stage_history":
        payload["updated_at"] = now
    scope.insert(table, payload)
    row = scope.get(table, record_id)
    if row is None:
        raise AgencyError(f"{table} could not be stored")
    return row


def _list(brand_id: str, table: str) -> list[dict[str, Any]]:
    with agency_conn() as conn:
        return BrandScope(conn, brand_id).select(table, order="created_at DESC")


def _project(row: dict[str, Any]) -> Project:
    return Project(
        id=row["id"],
        brand_id=row["brand_id"],
        name=row["name"],
        status=ProjectStatus(row["status"]),
        client_id=row["client_id"],
        description=row["description"],
        starts_on=_parse_date(row["starts_on"]),
        ends_on=_parse_date(row["ends_on"]),
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _task(row: dict[str, Any]) -> Task:
    return Task(
        id=row["id"],
        brand_id=row["brand_id"],
        project_id=row["project_id"],
        title=row["title"],
        status=TaskStatus(row["status"]),
        assignee=row["assignee"],
        due_on=_parse_date(row["due_on"]),
        notes=row["notes"],
        sort_order=int(row["sort_order"]),
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _deliverable(row: dict[str, Any]) -> Deliverable:
    return Deliverable(
        id=row["id"],
        brand_id=row["brand_id"],
        project_id=row["project_id"],
        title=row["title"],
        status=DeliverableStatus(row["status"]),
        task_id=row["task_id"],
        due_on=_parse_date(row["due_on"]),
        notes=row["notes"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _lead(row: dict[str, Any]) -> Lead:
    return Lead(
        id=row["id"],
        brand_id=row["brand_id"],
        title=row["title"],
        stage=LeadStage(row["stage"]),
        client_id=row["client_id"],
        contact_id=row["contact_id"],
        source=row["source"],
        value_cents=None if row["value_cents"] is None else int(row["value_cents"]),
        notes=row["notes"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _history(row: dict[str, Any]) -> LeadStageHistory:
    return LeadStageHistory(
        id=row["id"],
        brand_id=row["brand_id"],
        lead_id=row["lead_id"],
        to_stage=LeadStage(row["to_stage"]),
        from_stage=row["from_stage"],
        note=row["note"],
        changed_at=_parse_ts(row["changed_at"]),
    )


def _campaign(row: dict[str, Any]) -> Campaign:
    return Campaign(
        id=row["id"],
        brand_id=row["brand_id"],
        name=row["name"],
        status=CampaignStatus(row["status"]),
        objective=row["objective"],
        starts_on=_parse_date(row["starts_on"]),
        ends_on=_parse_date(row["ends_on"]),
        notes=row["notes"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _idea(row: dict[str, Any]) -> ContentIdea:
    return ContentIdea(
        id=row["id"],
        brand_id=row["brand_id"],
        title=row["title"],
        body=row["body"],
        status=ContentIdeaStatus(row["status"]),
        source=row["source"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _template(row: dict[str, Any]) -> Template:
    return Template(
        id=row["id"],
        brand_id=row["brand_id"],
        name=row["name"],
        kind=TemplateKind(row["kind"]),
        body=row["body"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _service(row: dict[str, Any]) -> ServiceTemplate:
    return ServiceTemplate(
        id=row["id"],
        brand_id=row["brand_id"],
        name=row["name"],
        description=row["description"],
        unit=row["unit"],
        default_unit_price_cents=int(row["default_unit_price_cents"]),
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _estimate(row: dict[str, Any]) -> Estimate:
    return Estimate(
        id=row["id"],
        brand_id=row["brand_id"],
        title=row["title"],
        status=EstimateStatus(row["status"]),
        client_id=row["client_id"],
        project_id=row["project_id"],
        currency=row["currency"],
        notes=row["notes"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _line(row: dict[str, Any]) -> EstimateLine:
    return EstimateLine(
        id=row["id"],
        brand_id=row["brand_id"],
        estimate_id=row["estimate_id"],
        description=row["description"],
        quantity=float(row["quantity"]),
        unit_price_cents=int(row["unit_price_cents"]),
        service_template_id=row["service_template_id"],
        sort_order=int(row["sort_order"]),
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _kpi(row: dict[str, Any]) -> KPIDefinition:
    return KPIDefinition(
        id=row["id"],
        brand_id=row["brand_id"],
        name=row["name"],
        campaign_id=row["campaign_id"],
        unit=row["unit"],
        target_value=None if row["target_value"] is None else float(row["target_value"]),
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _metric(row: dict[str, Any]) -> MetricEntry:
    return MetricEntry(
        id=row["id"],
        brand_id=row["brand_id"],
        kpi_id=row["kpi_id"],
        value=float(row["value"]),
        recorded_on=_parse_date(row["recorded_on"]) or date.min,
        campaign_id=row["campaign_id"],
        note=row["note"],
        created_at=_parse_ts(row["created_at"]),
    )


def _competitor(row: dict[str, Any]) -> Competitor:
    return Competitor(
        id=row["id"],
        brand_id=row["brand_id"],
        name=row["name"],
        website=row["website"],
        notes=row["notes"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )


def _note(row: dict[str, Any]) -> ResearchNote:
    return ResearchNote(
        id=row["id"],
        brand_id=row["brand_id"],
        title=row["title"],
        competitor_id=row["competitor_id"],
        body=row["body"],
        source_url=row["source_url"],
        created_at=_parse_ts(row["created_at"]),
        updated_at=_parse_ts(row["updated_at"]),
    )
