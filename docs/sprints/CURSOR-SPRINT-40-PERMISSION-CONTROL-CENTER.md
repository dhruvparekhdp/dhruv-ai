# Cursor Sprint 40 — Permission Control Center

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects (run right after Sprint 33; required before Sprint 37)  
**Depends on:** Sprint 33 (project registry, D-045 to D-050 recorded) merged. **Split delivery:** PCC-01 to PCC-06 and PCC-09 (backend, API, simulator, audit, docs) run right after Sprint 35. PCC-07 and PCC-08 (the page and clients) run as soon as Sprint 22's UI components are merged; until then the API is usable and a minimal read-only table is served on the existing Agents page.  
**Estimate:** 9–12 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md) (owner decisions; D-049)  
**Purpose:** Owner decision: "all types of access with permission and confirmation, and a detail page to overview permission control". This sprint delivers:
1. **one policy table** that governs every action Jarvis can take, in Jarvis and in every project;
2. **a Permission Control Center page** where Dhruv sees, simulates, tightens and loosens that policy and audits everything that used it.

## Starting point (verified 1 Dec 2026)

- **Policy levels** (`app/tools/policy.py`): `read`, `internal_write`, `external`, `dangerous`.
- **Approvals:** single-use, bound to a SHA-256 of tool name plus canonical parameters, expiring after `JARVIS_APPROVAL_TTL_SECONDS` (15 minutes) (D-034).
- **Grants:** per agent in YAML (tools plus capabilities). Order-like names are denied in `check_permission`.
- **Docs:** `docs/architecture/permission-matrix.md` describes the rules in prose. There is no UI for policy, only an Approvals page for pending items.

## The policy model

**Table** `permission_policy`, one row per **action**. An action is a tool (`web.fetch`), a project control action (`crypto.control.kill_switch_on`), or a system action (`policy.loosen`, `money.withdraw`):

| Field | Meaning |
|---|---|
| `action` | Registered name. Unknown names are denied (no default allow) |
| `domain` | `jarvis`, `fleet`, `web`, `memory`, `documents`, `mail`, `crypto`, `nse`, `docai`, `money`, `policy` |
| `level` | L0 observe · L1 operate · L2 reduce risk · L3 paper · L4 increase live risk · L5 money movement |
| `enabled` | Off means refused with "disabled by policy" |
| `confirmation` | `none` · `approve` · `approve+step_up` · `approve+step_up+cooldown+second_confirm` |
| `expiry_seconds` | Approval lifetime for this action (e.g. 120 for L4) |
| `channels` | Where confirmation may happen: `web`, `ios`, `watch`, `telegram` |
| `initiators` | Who may initiate: `owner`, `agent:<id>`, `schedule`, `market_watch` |
| `limits` | Action-specific caps (JSON): per-order notional, per day, per hour |
| `cooldown_seconds` | For loosening and live switches |
| `version`, `changed_by`, `changed_at`, `reason` | History; append-only versions |

**Defaults** are seeded from code and must equal today's behaviour. Each risk level is at least as strict as the plan's control-level table. `money.*` rows ship `enabled: false`.

**Enforcement order** in `check_permission` and `execute_tool`:
1. registry;
2. agent grant;
3. policy row (`enabled`, `initiators`, `limits`);
4. confirmation per the row;
5. engine checks (for projects).

**Tightening vs loosening:**
- **Tightening** applies immediately: disable, stricter confirmation, lower limits, fewer channels.
- **Loosening is itself the action `policy.loosen`** (L4): a diff preview, step-up, a cooldown (default 24 hours) and a second confirmation.

## Tickets

### PCC-01 — Policy store and seeding

- **Store.** The `permission_policy` table and a version history table, on both databases.
- **Seeding.** At boot, every registered tool and project control action gets a row if missing, using code defaults derived from its current policy level. **Existing rows are never overwritten.**
- **Drift.** A tool in code with no policy row, or a row with no tool, is reported.

**Acceptance:**
- Seeding idempotency test.
- Defaults reproduce today's approval behaviour (the existing permission tests stay green unchanged).
- The drift report is tested.

### PCC-02 — Enforcement through the policy

`check_permission` and `execute_tool` read the row (cached, invalidated on change). The order-like name denial remains for **agent-initiated** execution (D-049).

**Acceptance:** a parametrised test per level:
- disabled refused;
- wrong initiator refused;
- confirmation required per row;
- a Telegram confirmation refused where `channels` excludes it;
- limits enforced.

### PCC-03 — Step-up and second confirmation

- **Step-up.** A server-verified fresh re-authentication (passcode re-entry, or Face ID attestation from iOS) at most 60 seconds old, attached to the approval.
- **Second confirmation.** A separate approval at least `cooldown_seconds` after the first, also with step-up.
- **Audit.** Both are recorded.

**Acceptance:** stale step-up refused; second confirmation before the cooldown refused.

### PCC-04 — Policy change API

- `GET /api/v1/permissions`: rows, versions, drift.
- `POST /api/v1/permissions/{action}/tighten`: immediate.
- `POST /api/v1/permissions/{action}/loosen`: creates a `policy.loosen` proposal with a diff, which takes effect only after its confirmation flow.
- `POST /api/v1/permissions/{action}/rollback/{version}`: tightening rollback immediate; loosening rollback follows the loosen flow.

**Acceptance:** API tests per path; the cooldown is enforced.

### PCC-05 — Simulator

`POST /api/v1/permissions/simulate` takes `{initiator, action, params, channel}`. It returns the decision path **without executing**: each check, pass or fail, what confirmation would be asked, and the effective limits.

**Acceptance:** simulator results equal real enforcement for a table of cases (the same code path in dry mode).

### PCC-06 — Unified audit

One query over:
- approvals;
- policy changes;
- tool executions (`tool_executions`);
- node dispatch log;
- trade proposals and events;
- project control audit, mirrored from the engines' `control_audit`.

**Filters:** time, domain, level, initiator, outcome. **Exports:** CSV and JSON.

**Acceptance:** fixture data from each source appears; filters tested.

### PCC-07 — The Permission Control Center page

Command mode, under System. Built with Sprint 22 components, **real data only**, mobile-usable:

1. **Header strip:**
   - global state ("Trading: paper only · Live: off · Money movement: off");
   - **emergency controls**: kill all trading, pause all agents, revoke all pending approvals, each one tap and instant;
   - the count of pending approvals.
2. **Overview matrix:** domains (rows) × levels L0–L5 (columns). Each cell shows the number of actions and the strictest and loosest confirmation in it, colour-coded. Clicking a cell filters the table.
3. **Action table:**
   - columns: action, domain, level, enabled, confirmation, channels, initiators, limits, last used, uses in 30 days, last changed;
   - search, filters, sorting;
   - row click opens the right inspector.
4. **Inspector (per action):**
   - plain-language explanation of what the action does and why its level;
   - the current rule;
   - version history with diffs;
   - recent uses (from the audit);
   - **Tighten** (immediate), **Loosen** (starts the cooldown flow with a preview of the risk change), **Disable**.
5. **Agents tab:**
   - each agent's grants: tools, capabilities and the policy rows it can initiate;
   - "what can this agent do without me?" (the L0/L1 list) and "what needs me?".
6. **Projects tab:** per project (crypto, NSE, DocAI, Jarvis):
   - control-v1 actions with their rows;
   - engine-side limits read live (for comparison with Jarvis caps; a warning if Jarvis is looser than the engine, which is not allowed);
   - live/paper state;
   - the go-live checklist state.
7. **Pending:**
   - approvals awaiting Dhruv, with countdown, risk report link and approve/deny (step-up where needed);
   - pending loosen requests with cooldown timers.
8. **Simulator tab:** form-based PCC-05.
9. **Audit tab:** PCC-06, with a timeline and export.
10. **Drift and health:** policy-vs-registry drift; actions never used in 90 days (candidates to disable); approvals expiring unused (friction hotspots).

**Acceptance:**
- UI tests (`tests/ui/`) for every tab at 375 px and 1440 px.
- The emergency buttons work against fixture engines.
- No number renders without a backing query.
- axe check clean.

### PCC-08 — Clients

- **iOS:** a read-only matrix and Pending with Face ID approvals.
- **Watch:** pending L2 approvals and the kill switch.
- **Telegram:** `/perm <action>` shows a rule; approvals obey `channels`.

**Acceptance:** API contract tests per client.

### PCC-09 — Docs

Regenerate `docs/architecture/permission-matrix.md` from the policy defaults (a script), so the document can never drift from code.

**Acceptance:** CI check that the generated document matches.

## Out of scope

- Multi-user roles (single-user by design).
- Enabling money movement: the row exists, disabled; enabling is Dhruv's act through the page.

## Done when

- Every action in Jarvis and the projects is governed by one visible policy.
- Dhruv can see, simulate, tighten instantly and loosen only through a cooled-down confirmation.
- Everything is audited in one place.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-40-PERMISSION-CONTROL-CENTER.md` following `docs/sprints/CURSOR-SPRINT-RULES.md` and D-049. Seeded defaults must reproduce today's behaviour exactly; existing permission tests must pass unchanged. Tightening is immediate; loosening always goes through `policy.loosen` with step-up, cooldown and second confirmation. Money-movement rows ship disabled. The page shows only real data.
