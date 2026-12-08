# Cursor Sprint 70 — Agency Golden E2E Harness

**Status:** Proposed, 8 Dec 2026 · **Run order:** after 53, 55, 58, 66, 68 (fixtures sufficient; ads/portal optional stubs)  
**Depends on:** Sprints 53, 55, 58, 66, 68; ideally 54  
**Estimate:** 5–7 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Master plan:** [`AGENCY-AUTOMATION-SPRINT-PLAN.md`](AGENCY-AUTOMATION-SPRINT-PLAN.md) §5  
**Purpose:** Prove the **fully automatic agency** with golden simulations — not only per-ticket tests.

## Tickets

### E2E-01 — Harness layout
1. `tests/e2e/agency/` with shared fixtures: 2 brands, accounts, voice vault docs, moderation policy, media assets, scripted engine.
2. Clock control (freeze IST) for multi-day sims.
3. Assertion helpers: `assert_no_owner_ping()`, `assert_majors(n)`, `assert_no_double_publish()`, `assert_brand_isolation()`.

**Acceptance:** helpers unit-tested; fixtures load both DBs.

### E2E-02 — 70-E1 Day-in-the-life
Enable autonomy → plan week → draft+QA → schedule → publish → first comment → sync inbox → hide spam → FAQ reply → metrics sync → morning brief.  
**Assert:** 0 owner routine pings; ≥1 published url; brief non-empty; memory candidate enqueued; context pack used.

### E2E-03 — 70-E2 Major day
Plant: legal comment, ads budget propose, portal MFA.  
**Assert:** exactly those majors queued; none auto-executed; routine still runs.

### E2E-04 — 70-E3 Crisis day
Spike negatives → pause schedule → `/halt` → retract wrong post drill.  
**Assert:** no further publishes; audit chain complete.

### E2E-05 — 70-E4 Two-brand isolation
Parallel `agency-ops` for A and B with distinctive tokens; fuzz outputs/drafts/inbox.  
**Assert:** zero leaks.

### E2E-06 — 70-E5 Restart / idempotency
Kill process mid-loop; restart; reconcile.  
**Assert:** no double publish; lease recovery.

### E2E-07 — 70-D1 Expired token
Mark account expired mid-week.  
**Assert:** reconnect major; no fabricated posts; honest brief line.

### E2E-08 — Catalog coverage map
Generate `docs/sprints/reports/AGENCY-CATALOG-COVERAGE.md` from test markers linking [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md) rows → test IDs. Fail CI if section 1–5 rows lack ≥1 test.

### E2E-09 — CI wiring
`make check` or agency tox env runs `pytest tests/e2e/agency -q`. Document runtime budget (<2 min target).

## Kickoff prompt

```
Implement Sprint 70 per CURSOR-SPRINT-70-AGENCY-E2E-HARNESS.md and master plan §5.
Fixture-only; both DBs; catalog coverage map required. Open unmerged PR.
```
