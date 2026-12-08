# Cursor Sprint — UI Happy Journey, Missing Wiring & Backend Fixes

**Created:** 5 Dec 2026 (from live E2E browser Happy Journey + full codebase/docs audit on `origin/main` `fdd17bd`)  
**Target branch:** `sprint/ui-happy-journey-fixes` from `origin/main` (`fdd17bd`)  
**Reference:** [`docs/SYSTEM-AND-TEST-MAP.md`](../SYSTEM-AND-TEST-MAP.md) · [`CURSOR-SPRINT-22-UI-REVAMP.md`](CURSOR-SPRINT-22-UI-REVAMP.md) · [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)

---

## Part 1 — UI & Happy Journey Bugs (Verified in Browser + `app/static/`)

- **UI-BUG-01 · `Project workshop` leaks onto all 14 pages:** `app/static/index.html:138` `<section class="card">` is missing `data-page="missions"`. Add `data-page="missions"` so it only renders on `#missions`.
- **UI-BUG-02 · White `Repository URL` input + silent empty submits:** Style `input[type="url"]` dark in `app/static/styles.css` (`index.html:144`). Add inline validation on empty `Project workshop` `Create` and empty `Create brand` (`#agency`).
- **UI-BUG-03 · Pre-login `401` on `GET /api/v1/greeting`:** Defer `/api/v1/greeting` until after auth succeeds.
- **UI-BUG-04 · Basic Chat (`#assistant`) UX & reload bugs:**
  1. Right-aligned user bubbles collide under the right vertical scrollbar — add `padding-right` on `#messages`.
  2. Reloading the page loses the chat transcript (`app.js:1646-1659` validates `sessionId` but never calls `GET /api/v1/session/{session_id}/messages`).
  3. No loading/thinking indicator while awaiting `POST /api/v1/command`.
  4. `👍` / `👎` feedback buttons lack a persistent selected/active (`aria-pressed="true"`) state.
  5. Echo mode gives a generic greeting to web-fetch queries instead of explaining a model key is needed.
- **UI-BUG-05 · Missions (`#missions`) hides failure reasons & lacks controls:** Show `error` / failure reason inline or in an expandable detail drawer (`/api/v1/missions/{id}/messages`), add Retry & Cancel (`POST /api/v1/missions/{id}/cancel`), fix `limit=5` N+1 polling (`app.js:657-703`), and add a 0-mission empty state.
- **UI-BUG-06 · Sidebar & Overview polish:** Hide `0`-count pill badges on `Missions` / `Approvals`, sync sidebar `[active]` state on in-page links (`Open assistant ↗`, `Toggle live telemetry`), and fix `01 / 12 MODULES` (`index.html:78`) to match the actual 14 routes.
- **UI-BUG-07 · AI Gateway (`#providers`) "View" & status bugs (`app.js:1053,1074`):** Only enable `View` / `Copy` / `Clear` when a key exists; populate `#provider-endpoint`, `#provider-model`, `#provider-protocol`, and `#provider-custom-name` on "View"; reset `provider-form-status` color on non-test messages.
- **UI-BUG-08 · Todo "Done" unhandled rejection (`app.js:1146-1152`):** Wrap `await api(...)` in `try/catch` and surface errors.
- **UI-BUG-09 · Agency load-before-auth bug (`app.js:761,1664-1676`):** Move `refreshAgency()` out of top-level script parse into `boot()` / route handler after auth.
- **UI-BUG-10 · Approvals buttons stuck disabled on error (`app.js:830-849`):** Re-enable Approve/Deny in `catch` and show errors in `refreshApprovals()`.
- **UI-BUG-11 · Memory inline edit DOM corruption (`app.js:1269-1281`):** Only exit `contentEditable` / commit text after `PUT /api/v1/memory/{id}` succeeds.
- **UI-BUG-12 · `/ws/logs` expired-token infinite retry (`app.js:1532-1572`), `/health` missing `r.ok` (`app.js:984,1637`), Dataset retry duplicating `<li>` (`app.js:1446`), and silent `catch (_)` (`app.js:394,1602`).**

---

## Part 2 — Already-Built Backend Features Missing from UI

- **UI-FEAT-01 · Persistent Chat Sessions, Titles & Groups (`S2`):** Wire `GET /api/v1/sessions`, `PATCH /api/v1/session/{id}`, and `GET /api/v1/session/{id}/messages` into `#assistant` (New Chat button, session list grouped by `group_name`, inline rename, click-to-load history).
- **UI-FEAT-02 · Todos Track Switcher & Rich Quick-Add:** Wire `POST /api/v1/todos/tracks/{track}` and `DELETE /api/v1/todos/{todo_id}` into `#tasks` with track filter pills and priority/due-date inputs.
- **UI-FEAT-03 · Brain Core & Memory Review UI:** Wire `app/brain/routes.py` (`/api/v1/memory/candidates*` accept/reject/correct, `/api/v1/brain/episodes*`, `/api/v1/briefing`) and add `scope` selector + Clear search (`×`) to `#memory`.
- **UI-FEAT-04 · Safe Markdown & Code Blocks in Chat (`UI-06`):** Escape HTML first, then render headings, bold, lists, links (`rel="noopener noreferrer"`), and copyable code blocks.
- **UI-FEAT-05 · Full Workshop & Fleet Controls:** Wire `GET /api/v1/project-workspaces` + `intake`/`patch`/`repair`/`pause`/`resume`/`cancel`/`cleanup`/`grants/revoke` in `#missions`, and `POST /api/v1/nodes/{id}/trust`, `DELETE /api/v1/nodes/{id}`, `/api/v1/skill-requests` in `#fleet` / `#agents`.
- **UI-FEAT-06 · Agency Studio & Claude Import Review UI:** Wire `agency/studio_router.py` (projects, tasks, deliverables, leads, campaigns, estimates, KPIs, competitors) + `agency/router.py` (contacts, calendar, onboarding) in `#agency`, and `/api/v1/imports/claude/*` in `#memory` / `#insights`.

---

## Part 3 — Backend Bugs, Security & Unwired Pipelines on `main` (`fdd17bd`)

- **BE-FIX-01 · `nodes/pc/agent.py` security & event loop:** Replace `shell=True` (`:184`) with `shlex.split` + `shell=False`, enforce non-empty `--allow` (`:342-344`), anchor relative paths in `_resolve()` (`:125`) to `self.roots[0]`, and run `tools.run()` (`:298`) via `asyncio.to_thread()`.
- **BE-FIX-02 · Resolve Schema Collisions:** Unify or delete duplicate `episodes` (`app/brain/episodes.py` vs `app/continuity/episodes.py`), `memory_candidates` (`app/brain/candidates.py` vs `app/continuity/candidates.py`), and `procedures` (`app/brain/procedures.py` vs `app/procedures/registry.py`) schemas.
- **BE-FIX-03 · Remove Stale Phase-1 Refusal (`app/agent/router.py:83-90`, `orchestrator.py:284-285`):** Update `is_supported()` so `CODING_AGENT`, `QUANT_TRADING`, and `OS_AUTOMATION` are not flagged with `_UNSUPPORTED_NOTE`.
- **BE-FIX-04 · Wire Alerts Pipeline:** Call `app/alerts/rules.py:evaluate()` and `app/alerts/store.py:record_batch()` from `app/schedule/jobs.py` so `GET /api/v1/alerts` actually receives alerts.
- **BE-FIX-05 · Wire Fleet Kill Switch:** Call `app/fleet/kill.py:assert_dispatch_allowed()` inside `NodeGateway.dispatch()` (`app/nodes/gateway.py:118`) and `/api/v1/nodes/dispatch` (`app/main.py:1912`).
- **BE-FIX-06 · Wire Plan Validator:** Call `app/missions/validate.py:validate_plan()` inside `planner.py` / `scheduler.py`.
- **BE-FIX-07 · Unblock Async Workspace Routes (`app/main.py:1752-1869`):** Wrap synchronous `subprocess.run` calls (`git.py`, `sandbox.py`, `lifecycle.py`) in `asyncio.to_thread()`.
- **BE-FIX-08 · Logging & Tracker Hygiene:** Log exceptions in `app/schedule/jobs.py:35-36` instead of bare `pass`, and update `docs/DHRUV-AI-MERGED.md` + `docs/DHRUV-AI-COMPLETED-PENDING-MERGE.md` to reflect `origin/main` `fdd17bd`.

---

## Kickoff Prompt for Cursor

```
Read CLAUDE.md, docs/SYSTEM-AND-TEST-MAP.md, docs/sprints/CURSOR-SPRINT-RULES.md, docs/sprints/CURSOR-SPRINT-22-UI-REVAMP.md, and docs/sprints/CURSOR-SPRINT-UI-HAPPY-JOURNEY-FIXES.md in full.
Create branch sprint/ui-happy-journey-fixes from origin/main (fdd17bd). Do NOT edit android/ or dhruv-ai/.
Execute in order:
1. Part 3 backend/security fixes (BE-FIX-01 through BE-FIX-08) with failing tests first.
2. Part 1 UI Happy Journey bugs (UI-BUG-01 through UI-BUG-12).
3. Part 2 missing UI wiring (UI-FEAT-01 through UI-FEAT-06), keeping UI-01..UI-18 design direction from Sprint 22.
Add Playwright UI tests + unit tests, run make check, write docs/sprints/reports/SPRINT-UI-HAPPY-JOURNEY-REPORT.md, and open an unmerged PR to main.
```
