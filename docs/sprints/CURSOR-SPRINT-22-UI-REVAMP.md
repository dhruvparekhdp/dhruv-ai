# Cursor Sprint 22 — UI Revamp: Ambient and Command Modes

**Status:** Proposed, 1 Dec 2026 · **Run order:** 14th  
**Depends on:** Sprints 12 and 13 merged, so sources, verification, episodes, the review queue and the brief exist to display  
**Estimate:** 10–14 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Source of the design:** `Dhruv_AI_Continuity_Memory_Codex_Handoff.md` §2 ("finalized: do not ask the user again") and §7 (Agent & Skills Centre).

## Finalized design (from the handoff)

**Command workspace:**
- **Layout:** hybrid, with left navigation, a central workspace and an optional right-side inspector.
- **Ambient AI core:** floating.
- **Frontend strategy:** reuse the existing frontend and evolve it incrementally.
- **Backend contracts:** preserve them.
- **Design target:** desktop and mobile in parallel.

**Visual direction:**
- A premium, restrained JARVIS look: graphite and dark surfaces, smoked glass, brushed titanium, a subtle dynamic glow.
- No noisy sci-fi decoration; clarity and task status dominate.

**Two modes on one engine:**
- **Ambient:** a floating AI core, voice-first and contextual.
- **Command:** a hybrid operations dashboard.

Both share sessions, missions, permissions, memory and conversations.

**Profiles** (Work, Personal, Development) never fragment identity or permissions.

**No fake data.** The UI must reflect real backend data and live mission state. No fake metrics or static status lights.

## Starting point (verified 1 Dec 2026)

- **Code:** a vanilla PWA, no build step:
  - `app/static/index.html` (261 lines);
  - `app.js` (1,438 lines, one file);
  - `styles.css` (548 lines);
  - `sw.js`.
- **Navigation:** 15 left-nav pages:
  - Overview, Assistant, Missions, Tasks & todos, Memory;
  - Approvals, Alerts & health, Fleet & devices;
  - Agents & tools, AI gateway, Agency studio, Insights, Setup walkthrough, Change log.
- **Known defect from the 1 Dec screenshots:** chat shows raw Markdown (`**iPhone 15 Pro Max**`).
- **No UI tests exist.**

## Tickets

| ID | Work | Acceptance |
|---|---|---|
| UI-01 | **Design tokens.** CSS variables for surfaces (graphite 900–600), glass (blur and opacity), titanium edges, one accent glow plus state colours (ok, warn, danger, info), type scale, spacing, radius and motion. `prefers-reduced-motion` disables animated glow. WCAG AA contrast | Contrast-check script passes; reduced motion verified |
| UI-02 | **Modules without a build.** Split `app.js` into ES modules (`<script type="module">`): `api.js`, `state.js`, `router.js`, `modes/ambient.js`, `modes/command.js`, `pages/*.js`, `components/*.js`. **Behaviour unchanged**, in its own commit first | UI-18 smoke passes before and after |
| UI-03 | **Mode switch.** Header toggle and `Ctrl/Cmd+J`. Persisted per device; deep links `#ambient` and `#command/<page>`. Switching keeps the conversation, scroll and any in-flight request | Send in Command, switch, the reply shows in Ambient |
| UI-04 | **Command layout.** Nav regrouped into Command (Overview, Assistant), Workspace (Missions, Todos, Memory, Knowledge), Operations (Approvals, Alerts & health, Fleet & devices, World) and System (Agents & Skills, AI gateway, Agency, Insights, Settings). Setup walkthrough and Change log move under Settings. **Right inspector:** for a reply, sources, tools, provider and model, escalation and verification; for a mission, its live timeline; for an approval, the exact calls | The inspector shows real `sources[]` from a fixture reply |
| UI-05 | **Ambient mode.** A floating core (SVG or canvas) with states `idle, listening, thinking, speaking, needs-approval, offline`, driven by real events (request lifecycle, WebSocket). Push-to-talk with the Web Speech API where available, typed fallback. Up to three contextual cards from real data: next todo, pending approval, a stale device or failed watcher. Replies are spoken (speech synthesis) and shown | State follows fixture events; no card renders without data |
| UI-06 | **Safe Markdown.** Escape HTML first, then render a subset: bold, italic, lists, inline and block code, links (`rel="noopener noreferrer"`), simple tables. `[1]`-style evidence markers become links to `sources` | An XSS fixture (`<img onerror>`, `javascript:` link) renders inert; the screenshot list renders bold |
| UI-07 | **Reply metadata row.** Provider · model · latency · escalated · verified (or "unverified") · tools used; thumbs with reasons (Sprint 13 CON-07) | All fields from a fixture |
| UI-08 | **Mission timeline** (handoff AGT-003, INT-003). From `/missions/{id}/messages`: tasks, agent per task, tool calls, approvals, evidence, retries and the outcome; live updates | Every message type renders from a fixture |
| UI-09 | **Approvals.** Cards show the exact call or batch (Sprint 08 SKL-008), risk, expiry countdown and the mission link | Approving consumes the matching approval in a test |
| UI-10 | **Agents & Skills Centre** (handoff §7, AGT-002, AGT-005). Agent profiles from `/api/v1/agents` (responsibility, tools, capabilities, budgets, model preference); tools with risk and policy; the skill-request backlog (`/api/v1/skill-requests`, status changes); the procedures library (Sprint 18, empty state until then); per-agent evidence metrics from telemetry (runs, success, failures, median latency, cost) | No metric without a backing query; empty states tested |
| UI-11 | **Knowledge and memory.** Memory candidates review (accept, edit, reject); memory browser with provenance; episodes list (Sprint 13); pack health and re-ingest (Sprint 10) | Accepting a candidate changes search results (integration test) |
| UI-12 | **Fleet.** Nodes, capabilities, connection and last seen; direct dispatch with a confirm dialog for delete and overwrite (Sprint 08 SKL-001 item 6); watchers with status and pause | The confirm dialog is required in the test |
| UI-13 | **World.** Events and country heat from `news.world`; feed age prominent; stale banner; source links | The stale fixture shows the banner |
| UI-14 | **Profiles.** Work · Personal · Development as **view filters only**: which todo tracks, packs and cards show | Tool grants are identical across profiles (API test) |
| UI-15 | **Scorecard** under Insights, from Sprint 11 runs; an empty state until runs exist | Renders a stored fixture run |
| UI-16 | **Mobile parity.** Usable at 375 px: nav becomes a bottom sheet, the inspector slides over, Ambient is full screen. PWA: bump the `sw.js` cache version; the offline shell says "offline" honestly | Screenshots at 375×812 and 1440×900 |
| UI-17 | **Polish.** Loading, empty and error states on every page; IST times; keyboard navigation with visible focus; one consistent icon set (replacing mixed glyphs such as ◈ ✳ ⌘); toasts for background events; `aria-live` for streamed replies; no dead links | axe check via Playwright finds no serious violations |
| UI-18 | **UI test harness.** `tests/ui/` with `pytest-playwright`. Starts the app on a temporary database with seeded fixtures and a scripted engine. Covers UI-03 to UI-17 at both viewports; screenshots saved as CI artefacts. Add a `test-ui` job to CI | Headless in CI; artefacts uploaded |

**[OWNER]** Review the screenshots of both modes and record "approved" or change notes in the sprint report before merge.

## Out of scope

- A frontend framework or build step.
- New backend features (only the read endpoints the UI needs, if missing, with tests).
- Native app UI (Sprint 16).

## Done when

- Both modes work on desktop and mobile over the same live data.
- Markdown renders safely.
- Every panel is backed by real API data.
- UI tests run in CI.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-22-UI-REVAMP.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. The design decisions in the Codex handoff §2 are final; do not re-ask them. Keep the vanilla PWA with no build step; split modules first with unchanged behaviour. Every number, badge and status must come from an API call; show an empty state instead of placeholder data. Escape before rendering Markdown.
