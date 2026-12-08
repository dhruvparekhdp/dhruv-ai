# Cursor Sprint 69 — Agency QA Gate & Remaining Ops

**Status:** Proposed, 8 Dec 2026 · **Run order:** after 55, 64, 68 (and 65 for collections)  
**Depends on:** Sprint 55, 58, 64, 68; Sprint 65 for invoice nudges  
**Estimate:** 8–11 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Master plan:** [`AGENCY-AUTOMATION-SPRINT-PLAN.md`](AGENCY-AUTOMATION-SPRINT-PLAN.md) §4  
**Closes misses:** publish QA, UTMs, change orders, recirculation, A/B winner, best-time hints, archive export, QBR templates, collections, disclaimers, platform changelog, onboarding access KPI.

## Record decisions

- **D-096 · No schedule/publish without passing the QA gate** when brand `qa_required=true` (default true for client brands). Gate is deterministic checks + optional model lint; failures block `content_plan_apply` / `publish_scheduled`.
- **D-097 · Out-of-scope work needs a change order major.** Agents may detect scope creep; they cannot expand retainer silently.

## Tickets

### QA-01 — Publish QA gate
1. Checks: broken/missing links (fixture HTTP), UTM required when `track_links=true`, character limits, media aspect, alt text present if image, AI disclosure if policy, vertical disclaimer macro attached when brand `vertical` in {finance, health, legal}.
2. `content.qa(item_id)` READ report; schedule/publish refuses on fail.
3. UI checklist on content drawer (62).

**Tests:** 69-U1, 69-E1, 69-P1 from master plan.

### QA-02 — Rework & cycle-time metrics
1. Track revision_count, brief_to_publish_hours, on_time_slot rate per brand/month.
2. Surface in weekly review (55) and performance report (64).

**Tests:** I — counters increment on revision/transition; E — report section present.

### QA-03 — Change orders
1. `agy_change_orders`: brand, project, description, cents, status `proposed|approved|rejected`.
2. Approving is major; sets project `scope_paused` until approved/rejected.
3. Tool `agency.propose_change_order`.

**Tests:** 69-I1; agent cannot approve.

### QA-04 — Recirculation + A/B
1. Evergreen pool: ContentItems tagged `evergreen` eligible for re-schedule after N days.
2. `content.ab_plan(group_id)` creates two variants; after window, `content.ab_conclude` picks winner by MetricEntry engagement (honest if insufficient data).
3. Recirculation/AB apply under routine grant only if originals were approved once.

**Tests:** 69-E2; insufficient data → no fake winner.

### QA-05 — Best-time hints
1. From MetricEntry hourly histograms → top 3 IST slots advisory on plan UI.
2. Never auto-force; plan may prefer hints.

**Tests:** U — histogram; E — plan notes include hint sources.

### QA-06 — Archive / export pack
1. `agency.export_client(client_id)` → zip/tar of content, metrics CSV, moderation log, invoices metadata — **no raw OAuth tokens**, no other brands.
2. Hook from offboarding (61).

**Tests:** 69-E3; secret scan on archive.

### QA-07 — QBR / 30-60-90 templates
1. Vault templates under `agency/templates/qbr.md`, `30-60-90.md`.
2. `agency.draft_qbr(brand_id, quarter)` fills from MetricEntry + episodes (66); verify on numbers.

**Tests:** E — draft cites metrics; invents none.

### QA-08 — Collections nudges
1. Job: invoices `sent` past due_on → mail.draft reminder (macro); day 15/30/45 cadence; never marks paid.
2. Optional pause new publish for that client when `pause_on_overdue` policy (major to enable).

**Tests:** 69-I2; no SMTP without approval/grant.

### QA-09 — Platform changelog + access KPI
1. `agy_platform_notes`: platform, note, at — owner or imported.
2. Onboarding: measure `time_to_verified_access_hours` when AccessItem flips to connected/healthy profile.
3. Brief line when access SLA breached.

**Tests:** I — KPI computed; brief includes breach.

## Kickoff prompt

```
Implement Sprint 69 per CURSOR-SPRINT-69-AGENCY-QA-AND-REMAINING-OPS.md and
AGENCY-AUTOMATION-SPRINT-PLAN.md test IDs 69-*. Record D-096/D-097. Open unmerged PR.
```
