# Cursor Sprint 62 — Agency Operator UI and Schema Depth

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 54 (tools exist); can start UI shell after Sprint 32 data layer  
**Depends on:** Sprint 32 (28 entities — done in-repo), Sprint 54 (agency tools + marketing agent)  
**Estimate:** 10–14 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** "all under one roof" — the Agency Studio page must operate every agency
entity humans need day to day, with fields rich enough for real client work, not name+notes stubs.

## Starting point (verified 8 Dec 2026)

- 28 entities with APIs; `agency_gaps` missing list empty.
- PWA Agency page: brand select, create brand (name/kind), create client (name/website), create
  content (title/body). No calendar, leads, campaigns, approvals, KPIs, access, estimates, projects.
- Models are intentionally thin; social still metadata until Sprint 53.
- Gap analysis: [`AGENCY-STUDIO-GAP-ANALYSIS.md`](AGENCY-STUDIO-GAP-ANALYSIS.md).

**Record decisions before coding:**

- **D-075 · Agency Studio is the operator surface for all `agy_*` entities.** Chat remains the
  agent entry; the page is the human control room. New agency capabilities ship with UI or an
  explicit "API-only until Sprint N" note — never a silent dead endpoint.
- **D-076 · Schema depth is additive and dual-dialect.** New columns are nullable or defaulted;
  migrations run on SQLite and Postgres; money stays integer cents + currency code.

## Tickets

### AUI-01 — Schema depth pass (fields the thin models need)

Extend (nullable/defaults; both DBs; isolation tests updated):

1. **Brand:** `timezone` (default `Asia/Kolkata`), `primary_locale`, `industry`, `website`,
   `logo_asset_id` (Sprint 58 when present), `status` (`active|paused|archived`).
2. **Client:** `industry`, `timezone`, `billing_email`, `billing_currency` (default `INR`),
   `retainer_cents`, `contract_starts_on`, `contract_ends_on`, `icp_tags` (JSON array),
   `health` (`green|yellow|red|unknown`), `portal_enabled` (bool, default false — Sprint 65).
3. **Contact:** `is_primary`, `whatsapp`, `linkedin_url`, `preferred_channel`
   (`email|whatsapp|telegram|phone`).
4. **Channel:** `account_id` (Sprint 53 social account FK, nullable), `cadence_per_week`,
   `timezone`, `is_primary`, `char_limit_override`, `utm_campaign_prefix`.
5. **Campaign:** `budget_cents`, `currency`, `channel_kinds` (JSON), `kpi_targets` (JSON),
   `funnel` (`awareness|consideration|conversion|retention`).
6. **ContentItem:** `media_asset_ids` (JSON), `hashtags` (JSON), `cta`, `utm`,
   `ai_assisted` (bool), `platform_post_id`, `variant_group_id`, `language`,
   `disclosure_text`, `tone_notes`.
7. **Lead:** `score` (0–100), `probability_pct`, `expected_close_on`, `lost_reason`,
   `utm_source` / `utm_medium` / `utm_campaign`.
8. **Project:** `service_line` (`social|ads|seo|web|content|retainer|other`),
   `budget_cents`, `priority` (`p0|p1|p2`).
9. **KPIDefinition / MetricEntry:** `source` (`manual|social|ads|ga4|mail|import`),
   `unit`, `direction` (`higher_better|lower_better`); MetricEntry gains `channel_id`,
   `campaign_id`, `external_id`.

**Acceptance:** migrations dual-dialect; old rows load; create/update round-trips; isolation green;
Decimal/cents rules unchanged.

### AUI-02 — Operator navigation shell

Replace the three-form Agency card with a workspace shell:

1. Brand switcher + health chip + "halt agency" deep link (Sprint 55 when present; disabled honestly before).
2. Tabs (or left nav): **Overview · CRM · Delivery · Content · Calendar · Campaigns · Approvals ·
   Access · Estimates · Insights · Settings**.
3. Overview: counts due this week, pending approvals, stalled leads, content in review, access gaps
   (from real APIs; empty states name what is missing).
4. Every list supports search/filter by status; create/edit drawers use the deepened fields.
5. Honesty: if Sprint 53 accounts are unconfigured, Access/Insights show `unconfigured`, not zeros.

**Acceptance:** Playwright UI tests cover brand switch, create lead, move content to review,
calendar slot list; mobile parity for primary flows; no fabricated metrics.

### AUI-03 — Content calendar board

1. Week/month calendar bound to `agy_calendar_slots` + content items.
2. Drag-reschedule calls existing reschedule API; conflicts warned.
3. Status colours match workflow; click opens revision history + approval actions.
4. Filter by channel kind and campaign.

**Acceptance:** fixture-driven UI test: schedule → reschedule → conflict warning.

### AUI-04 — Approvals and access checklist UI

1. Approvals queue: pending content transitions and (when 53 exists) publish cards summary.
2. Access checklist: platform × status; link "Connect" disabled until Sprint 53 with tooltip
   pointing at connector setup; `granted` without `account_id` labelled **"checklist only"**.

**Acceptance:** cannot mark social as live-connected from UI without a social account row.

### AUI-05 — ChannelKind / AccessPlatform expansion (enums only)

Add enum values (still metadata until adapters exist): `threads`, `whatsapp_business`,
`google_business`, `pinterest`, `telegram_channel`. Update template seed stubs with character
limits where known; unknown limits → validate only presence.

**Acceptance:** API accepts new kinds; UI select lists them; no network calls.

### AUI-06 — Demo seed + docs

1. Expand demo seed: one agency brand, two clients, mixed channels, a week of calendar, pipeline
   with 5 leads, one estimate, KPI defs with empty metrics.
2. Update `docs/architecture/permission-matrix.md` and SKILLS-CATALOG Agency row to "UI + stores;
   agents via Sprint 54".

**Acceptance:** `make check` green; seed idempotent.

## Out of scope

- Live OAuth / publish (53), media binaries (58), ads APIs (64), client portal auth (65),
  standing grants (55).

## Kickoff prompt

```
Implement Cursor Sprint 62 (Agency Operator UI and Schema Depth) per
docs/sprints/CURSOR-SPRINT-62-AGENCY-OPERATOR-UI-AND-SCHEMA.md and CURSOR-SPRINT-RULES.md.
Failing tests first; dual-dialect for schema; Playwright for the shell. Do not add social
network calls. Record D-075 and D-076 in DECISIONS.md before code. Open a PR; do not merge.
```
