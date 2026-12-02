# Cursor Sprint 32 — Agency Studio Completion

**Status:** Proposed, 1 Dec 2026 · **Run order:** 16th  
**Depends on:** Sprint 21 (CI on both databases) merged  
**Estimate:** 7–10 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Owner decision 7:** keep the agency module; agency building is a core domain  
**Purpose:** Finish the agency module's data layer so Sprint 15's agency tools, the marketing agent and Sprint 22's Agency page have real data to work with.

## Starting point (verified 1 Dec 2026 by mapping `agency/models.py` to code)

**28 model classes** in `agency/models.py`. 5 SQL migrations in `agency/migrations/`. The router is mounted at `/api/agency`.

| Has storage or API code | Model only, no store or router (15) |
|---|---|
| Brand, Client, Contact, Channel, ContentItem, ContentRevision, CalendarSlot, ChannelTemplate, TemplateField, Approval, Approver, BrandProfile, AccessItem | **Lead, LeadStageHistory, Project, Task, Deliverable, Template, Campaign, ContentIdea, KPIDefinition, MetricEntry, Competitor, ResearchNote, ServiceTemplate, Estimate, EstimateLine** |

The isolation tests (`tests/test_agency_isolation.py`) enforce brand scoping. The conftest resets about 30 `agy_*` tables.

## Tickets

Each ticket adds, for its entities:
- a store (functions in the module's existing style, brand-scoped through `agency/scope.py`);
- router endpoints (list, get, create, update, archive; no hard delete unless the model says so);
- a migration only if the tables do not already exist in `0001_agency_domain.up.sql` (**check first**; many may already be defined);
- tests on both databases, including isolation.

| ID | Entities | Notes |
|---|---|---|
| AGS-01 | Project, Task, Deliverable | Status enums already in models; task belongs to project; deliverable due dates in IST |
| AGS-02 | Lead, LeadStageHistory | Stage changes append history; never rewrite it |
| AGS-03 | Campaign, ContentIdea | Idea → content item promotion reuses the existing `ContentItem` workflow |
| AGS-04 | Template, ServiceTemplate | Service templates feed estimates |
| AGS-05 | Estimate, EstimateLine | Totals computed in Python with `Decimal`, never floats; GST handling only if a field exists, otherwise noted as a gap; status transitions tested |
| AGS-06 | KPIDefinition, MetricEntry | Metric values are entered or imported, never invented; charts in Sprint 22 show only stored entries |
| AGS-07 | Competitor, ResearchNote | Research notes can cite sources (URL, date); feeds the research agent later |
| AGS-08 | **Seed and demo data** | Extend `agency/seed.py` with a clearly marked demo brand (`[demo]` prefix) for UI tests only; never mixed with real brands; removable with one command |
| AGS-09 | **Module docs** | `agency/docs/` describes each entity, status flow and endpoint; the README lists all 28 entities as implemented |

### AGS-10 — Coverage check

A test fails if any `Model` subclass in `agency/models.py` lacks a store function and a router path, unless it is listed in an explicit exemption with a reason.

**Acceptance:** the test passes with no exemptions, or with documented ones only.

## Out of scope

- Agent tools over these entities (Sprint 15).
- The UI (Sprint 22).
- Billing and invoicing integrations.

## Done when

All 28 entities have store, API and tests on both databases with brand isolation, and the coverage check guards against regressions.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-32-AGENCY-STUDIO-COMPLETION.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Check `agency/migrations/0001_agency_domain.up.sql` before writing any migration; reuse existing tables. Follow `agency/store.py` and `agency/scope.py` conventions exactly. Money uses `Decimal`. Every endpoint is brand-scoped and covered by isolation tests.
