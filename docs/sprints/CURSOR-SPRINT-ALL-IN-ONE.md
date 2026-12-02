# Cursor Sprint — All-in-one build, test and review

**Status:** Ready, 1 Dec 2026  
**Executes:** the whole of [`docs/MASTER-PLAN.md`](../MASTER-PLAN.md), plus the UI revamp (Ambient and Command modes) from `Dhruv_AI_Continuity_Memory_Codex_Handoff.md` and the security findings in `~/Downloads/dhruv-ai-comprehensive-review.md`.  
**Skill status to keep current:** [`docs/brain/SKILLS-CATALOG.md`](../brain/SKILLS-CATALOG.md)  
**Deployment:** [`docs/CI-CD-EC2.md`](../CI-CD-EC2.md)  
**Size:** about 105–160 engineering days of work. It cannot be done in one session. It is written to be **resumed**: every stage ends in a test gate, a tag and a ledger entry, so any Cursor session can pick up exactly where the last one stopped.

---

## 1. How to run this sprint

### 1.1 Branch, commits, tags

1. **Start from the current dirty checkout without losing anything.** Report `git status`, the branch (`review/all-open-prs` on 1 Dec) and HEAD (`af26bef`). Commit the existing uncommitted work as Stage 0 (S0-01). Never `reset`, `clean`, `stash drop` or switch away from uncommitted work. The nested `dhruv-ai/` clone is a separate repository: never edit, commit or delete it.
2. **Branch.** Create `build/all-in-one` from that commit. All work in this repository lands there.
3. **Commits.** One commit per ticket, message `<ID>: <summary>`. No `Co-Authored-By` or session lines (`CLAUDE.md`).
4. **Stage tags.** After each stage gate passes, tag `stage/S<n>-done` and update the ledger (1.3).
5. **Other repositories.** Work in the crypto engine, NSE engine and DocAI happens in those repositories on their own `build/jarvis-integration` branches, with their own tests. List each one in the ledger.

**Merge plan.** The owner reviews and merges at the end (S18). One exception is recommended: **S1 fixes live security holes in production.** When S1's gate passes, offer Dhruv a separate PR of S1 alone so production is not exposed for months. He decides.

### 1.2 Ground rules (all stages)

- **Invariants and decisions.** `CLAUDE.md` invariants are law. Read `docs/DECISIONS.md` before architecture changes. Record each new decision there **before** the code that depends on it.
- **Tests.**
  - Every storage change passes on SQLite **and** Postgres (2.2).
  - Tests never touch the network or spend tokens: use scripted engines and fixture servers bound to localhost.
  - Every bug fix starts as a failing test.
- **Honesty.**
  - No fabricated data, model IDs, prices, events or metrics.
  - UI shows only real backend data: no placeholder numbers that look live.
  - Missing input is reported, not guessed.
- **No production actions.** No deploy, no DNS, no AWS change, no secret creation. These are `[OWNER]` steps (1.4).
- **Baselines.** Keep `make check` green. Only add debt with `make baseline` when the new entry matches an already-accepted pattern (e.g. tool handler `arg-type`); say so in the commit.
- **Comments.** Explain *why*. Match surrounding style. No narration comments.

### 1.3 The ledger

Create `docs/sprints/ALL-IN-ONE-LEDGER.md` in S0. Update it after **every** ticket:

```markdown
| ID | Status | Commit | Tests added | Gate evidence | Notes / owner needs |
|----|--------|--------|-------------|---------------|---------------------|
| S1-03 | done | abc1234 | tests/test_node_shell.py (7) | make check ✓ · PG ✓ | — |
| S5-02 | blocked-owner | — | — | — | needs CRYPTO_INTEGRATION_API_TOKEN on staging |
```

Status values: `todo · in-progress · done · blocked-owner · blocked-external · deferred`.

A session always starts by reading the ledger and continuing with the first ticket that is not `done` and not blocked.

### 1.4 Owner-blocked work

A ticket marked **[OWNER]** needs Dhruv: keys, AWS, GitHub settings, devices, consent, writing questions, external merges, or a decision. When Cursor reaches one:

1. Do every part that does not need the owner.
2. Mark it `blocked-owner` in the ledger, stating exactly what is needed.
3. Continue with the next ticket.

Never fake the owner step (for example, by mocking a live check and calling it done).

---

## 2. Test strategy

### 2.1 Layers

| Layer | What | Command | When |
|---|---|---|---|
| Unit and API | pytest, scripted engines, fixture servers | `make test` | Every ticket |
| Both databases | Same suite on Postgres 16 | 2.2 | Every storage ticket; every gate |
| Lint, types, baselines | ruff, mypy, baseline drift | `make lint typecheck` | Every ticket |
| Security | gitleaks, pip-audit, bandit | `make security` | Every gate |
| Skill smoke (offline) | Every tool through `execute_tool` on a temp database | `python scripts/skill_smoke.py --offline` | Every gate from S2 |
| Contracts | trading-v1, world-v1, DocAI schemas against fixtures | `pytest tests/contracts -q` | S5, S13, S18 |
| UI end-to-end | Playwright (Python) against a local server with fixture data | `pytest tests/ui -q` | S10 onward |
| Node end-to-end | Real `nodes/pc/agent.py` against a local server | `pytest tests/e2e/test_node_live.py -q` | S1, S7, S11, S18 |
| Live staging smoke [OWNER keys] | Real providers, node and engines on staging | `python scripts/skill_smoke.py --live --base-url …` | S18 |
| Evaluations [OWNER budget] | Domain scorecard against a frontier baseline | `python -m evals.run …` | S17, S18 |
| Devices [OWNER] | iPhone, watch, Android builds and voice | Checklists in S15 | S15, S18 |

### 2.2 Postgres locally

```bash
docker run -d --name jarvis-pg -e POSTGRES_USER=jarvis -e POSTGRES_PASSWORD=jarvis \
  -e POSTGRES_DB=jarvis_test -p 5432:5432 postgres:16
JARVIS_TEST_DATABASE_URL=postgresql://jarvis:jarvis@localhost:5432/jarvis_test .venv/bin/python -m pytest -q
```

### 2.3 Stage gate (run at the end of every stage)

```bash
make check                                              # lint, typecheck, test (SQLite), security
JARVIS_TEST_DATABASE_URL=postgresql://jarvis:jarvis@localhost:5432/jarvis_test .venv/bin/python -m pytest -q
.venv/bin/python scripts/skill_smoke.py --offline       # from S2
.venv/bin/python -m pytest tests/ui -q                  # from S10
```

All green → tag `stage/S<n>-done`. Record the counts (passed, skipped) in the ledger. If a test is skipped, the ledger names it and the reason.

---

## 3. Stages

Order matters: trust before capability, backend before the UI that shows it. Tickets inside a stage may run in any order unless noted.

| Stage | Theme | Source |
|---|---|---|
| S0 | Land current work, ledger, baseline | Sprint 08 BRN-001 |
| S1 | Security | Sprint 08 SKL-001/002, Downloads review |
| S2 | Honesty and visibility | Sprint 08 SKL-007/009/012 |
| S3 | CI/CD and operations | `CI-CD-EC2.md`, master plan O-1 to O-7 |
| S4 | Brain, providers, chat skills | Sprint 08 BRN-002/008, SKL-004/005/006/008 |
| S5 | Trading and world news | Sprint 08 SKL-003, BRN-003 to 007 |
| S6 | Grounded answers and character; evaluation harness | Master plan Sprint 12; Sprint 11 EVL-001/003 |
| S7 | Web search and browser | Sprint 09 |
| S8 | Knowledge packs | Sprint 10 |
| S9 | Continuity and initiative | Master plan Sprint 13 |
| S10 | UI revamp: Ambient and Command modes | Codex handoff §2, §7 |
| S11 | Code workshop | Master plan Sprint 14 |
| S12 | Business skills | Master plan Sprint 15 |
| S13 | Documents to action with DocAI | Master plan Sprint 17 |
| S14 | Mail and calendar | Master plan Sprint 19 |
| S15 | Voice and presence | Master plan Sprint 16 |
| S16 | Procedures and the Agent & Skills Centre backend | Master plan Sprint 18; handoff §6, §8–9 |
| S17 | Evaluations, scorecard, fine-tune gate | Sprint 11 |
| S18 | Final verification and review package | — |

---

### S0 — Land current work and set up

**S0-01 Commit the existing work.** Group the uncommitted changes into reviewable commits:
- (a) chat context and memory context (pre-existing work);
- (b) D-041 chat ladder (`app/agent/orchestrator.py`, `app/tools/cloud/devices.py`, `escalation.py`, `app/gaps/`, `tests/test_chat_ladder.py`);
- (c) D-042 knowledge lookup;
- (d) docs: master plan, sprints, catalog, CI/CD;
- (e) any remaining owner changes (iOS, Android, static, settings), each in its own commit with a neutral message.

Do not commit `data/`, `tmp/`, `output/`, `*.zip`, `:-` or the nested `dhruv-ai/`. Check `.gitignore` and ask if unsure.

**S0-02 Ledger.** Create the ledger (1.3) with every ticket ID from this document set to `todo`.

**S0-03 Baseline.** Run the full gate (2.3, both databases). Record counts. Fix nothing yet: anything red becomes S0-04.

**S0-04 Fix any baseline red** found in S0-03 before S1 starts.

**S0-05 [OWNER] Live smoke.** The smoke table from Sprint 08 BRN-001, run on the current production or staging with real keys. Cursor prepares the checklist; Dhruv runs it and pastes results into the ledger.

**Gate:** 2.3 green on both databases.

---

### S1 — Security (do before anything widens capability)

Reproduce every finding as a failing test first. The Downloads review is undated: **verify each claim against current code; if already fixed, record "verified fixed" with the test that proves it.**

| ID | Fix | Detail |
|---|---|---|
| S1-01 | Node shell safety | Sprint 08 SKL-001 items 1–3: default-deny allowlist, argv without a shell, metacharacters refused, run inside the root |
| S1-02 | Node file paths and overwrite | SKL-001 items 4–5: relative paths resolve to the root; overwriting an existing file parks for approval (record decision) |
| S1-03 | Direct dispatch | SKL-001 item 6 (owner decision): stays approval-free for Dhruv only after S1-01/02; audit log table `node_dispatch_log`; `confirm: true` required for `fs.delete` and overwrite |
| S1-04 | Node credentials location | SKL-001 item 7: `node.json` moves to `~/.config/jarvis-node/`, with migration from the old path |
| S1-05 | SSRF guard, shared | SKL-002 / Sprint 09 WEB-001: one `app/core/netguard.py` used by `web.fetch`, `http.check`, watchers, **provider endpoints** (review #4) and the world/trading adapters. Blocks private, loopback, link-local, CGNAT and metadata addresses on every redirect hop; pins the resolved IP |
| S1-06 | Local passcode page | Review #1. Live nginx returns 404 for `/jarvis/local/passcode` today (checked 1 Dec), but the code trusts `request.client.host`, which a proxy makes loopback. Allow the page only if (a) no `X-Forwarded-For`/`Forwarded` header is present, (b) the peer is loopback, and (c) no passcode is set yet, or `JARVIS_LOCAL_RESET=1` is set in the environment |
| S1-07 | JWT/dev secret fallback | Review #6: verify. If any signing secret falls back to a constant, refuse to start outside `JARVIS_DEV_INSECURE` |
| S1-08 | Memory scope leak | Review #7, brain plan B0: an empty scope must not mean "all scopes" for agents. `memory.search` from a mission sees only its own mission scope plus explicitly granted user/project scopes. Test a mission cannot read another mission's scratch |
| S1-09 | Telegram token in logs | Review #8: the httpx request log includes the bot URL. Set the `httpx` logger to WARNING, and add a log filter redacting `bot<digits>:<token>` patterns everywhere. Test with captured logs |
| S1-10 | `extract_document` file read | Review #9: restrict to an upload directory (`/var/lib/jarvis/uploads`) and refuse any other path. Full rework in S13 |
| S1-11 | Encryption key durability | Review #10: the provider-secret key must live in a persistent path or the environment, never be regenerated silently. If keys exist but the key is missing, `/ready` reports "provider keys unreadable" |
| S1-12 | IMDSv2 [OWNER] | `CI-CD-EC2.md` §3b |
| S1-13 | Node end-to-end test | `tests/e2e/test_node_live.py` starts a local server and the real node agent on a temp root. It replays every bypass from the 1 Dec audit (`ls; cat /etc/passwd`, `rm -rf`, `$(…)`, absolute paths, no allowlist) and asserts refusal; relative `fs.read` works |

**Gate:** 2.3 plus `tests/e2e/test_node_live.py`. **Offer the S1-only PR (1.1).**

---

### S2 — Honesty and visibility

| ID | Fix | Detail |
|---|---|---|
| S2-01 | Missions cannot fake success | SKL-007: echo engine → `FAILED` "no model configured"; planner fallback flagged; "answered without tools" flag |
| S2-02 | Every integration in health | SKL-009 plus review #12: adapters are created once and registered in `adapter_registry`, so circuit breakers keep state across calls; `/ready` and `/api/v1/adapters/health` list crypto, NSE, OCR/DocAI, world feed, search and providers with `unconfigured / healthy / degraded / down` |
| S2-03 | Remove stale refusals | Delete the Phase-1 assumptions in `app/agent/router.py` (`is_supported`, `_UNSUPPORTED_NOTE`) now that chat uses tools; intent becomes a routing hint only. Update `tests/test_router.py` |
| S2-04 | Mood path off the event loop | Review #14: `run_mood_checkin` → `engines.complete` runs in `asyncio.to_thread` like the agent loop. Test that a slow engine does not block a concurrent request |
| S2-05 | Skill smoke suite | SKL-012: `scripts/skill_smoke.py` with `--offline` (CI) and `--live` (staging). Offline mode fails on any registered tool that no agent uses and that has no exemption entry |
| S2-06 | Mission depth and watcher interval | Review: enforce `Budget.max_depth` on follow-up requests; honour each watcher's `interval_seconds` |

**Gate:** 2.3 plus `skill_smoke.py --offline`.

---

### S3 — CI/CD and operations

| ID | Work | Detail |
|---|---|---|
| S3-01 | CI on both databases | Replace `.github/workflows/ci.yml` with `CI-CD-EC2.md` §2 (adds `test-postgres`, `ci-ok`, `workflow_call`) |
| S3-02 | Deploy workflow and script | Add `.github/workflows/deploy.yml` (§6) and `deploy/ec2/deploy.sh` (§4a) to the repository, with a `deploy/ec2/README.md` pointing to the runbook. The workflow is inert until the GitHub variables exist |
| S3-03 | Deploy script tests | `tests/test_deploy_script.py` runs `deploy.sh` under `bash -n` and `shellcheck` if available, and asserts the sha validation regex and environment table |
| S3-04 | [OWNER] AWS + GitHub setup | `CI-CD-EC2.md` §1, §3, §4, §5. Cursor prepares exact commands with placeholders filled from the ledger; Dhruv runs them |
| S3-05 | Postgres connection pool | Review #15: `psycopg_pool.ConnectionPool` for Postgres URLs (Neon), sized small (min 1, max 5); SQLite unchanged. Tests on both databases |
| S3-06 | Mission resume after restart | O-4: on boot, resume `RUNNING`/`PARKED` missions with valid leases; an approval decided after a restart continues its mission; node loss reschedules an idempotent task or fails it with a reason |
| S3-07 | Monitoring basics | O-5: a scheduled self-check job records stale feeds, missed schedule jobs, provider failures, disk usage and backup age into alerts; the Alerts page shows them |
| S3-08 | Split `app/main.py` | O-7: move routes into `app/api/<tag>.py` routers, mechanical only, with the same paths and responses. Do it in one commit per router; tests must not change |
| S3-09 | Scheduler on [OWNER] | O-1: `JARVIS_SCHEDULE=1` on the live host; reminder round-trip on Telegram |
| S3-10 | Backups [OWNER] | O-2: pre-deploy SQLite backup (script does it); Neon `pg_dump` before risky releases; one restore drill recorded |

**Gate:** 2.3. After S3-04, a merged docs-only PR deploys to staging and the §8 verification table in `CI-CD-EC2.md` is filled in.

---

### S4 — Brain, providers and chat skills

Follow the ticket text in Sprint 08 for each.

| ID | Ticket |
|---|---|
| S4-01 | BRN-002 stronger escalation: `DEEP_PROVIDER`/`DEEP_MODEL`, model-ID validation, refuse same-model escalation, `escalated` in API, deep cap |
| S4-02 | BRN-008 providers with privacy classes and roles; OpenRouter as fallback; 429 cooldown |
| S4-03 | SKL-004 `memory.propose` plus review queue API (`GET/POST /api/v1/memory/candidates`, accept/edit/reject); IST dates |
| S4-04 | SKL-005 `todos.next`, `todos.list`, `todos.add` with reminders. **Merge work tasks into todos** (owner decision 5): migrate rows, keep recurrence, keep `/api/v1/tasks` as a deprecated alias for one release |
| S4-05 | SKL-006 watchers API and `watchers.status`; `http.check` granted to `operator` |
| S4-06 | SKL-008 approval batches (record decision); Telegram shows the list |
| S4-07 | [OWNER] Gemini deep model name and cap; provider privacy classes for Groq and Gemini after reading their terms |

**Gate:** 2.3. Scripted-engine tests for each new chat path.

---

### S5 — Trading and world news

| ID | Ticket | Repository |
|---|---|---|
| S5-01 | SKL-003: implement trading-v1 `/integration/v1/*` (envelope, bearer token) against `docs/contracts/trading-v1` | crypto engine |
| S5-02 | SKL-003: the same for NSE after confirming its deployment [OWNER: where it runs] | NSE |
| S5-03 | D-044: trading reads become policy READ; trading tools added to the chat assistant (read-only); portfolio answers keep currencies and paper/shadow separate | Jarvis |
| S5-04 | BRN-003: `/api/feed/world/v1`, token, contract doc `docs/contracts/world-v1/` | crypto engine + Jarvis docs |
| S5-05 | BRN-004/005: world adapter and `news.world` (record D-043) | Jarvis |
| S5-06 | BRN-006: `world_snapshots` (SQLite on EC2, not Neon, per free-tier plan), `news.changes`, briefing world section | Jarvis |
| S5-07 | BRN-007: feed quality, more sources, taxonomy, country tagging; before/after numbers | crypto engine |
| S5-08 | [OWNER] tokens on staging; live check of each trading resource and the world feed | — |

**Gate:** 2.3 plus contract tests in all three repositories.

---

### S6 — Grounded answers and character; evaluation harness

New detail (master plan Sprint 12):

| ID | Work | Acceptance |
|---|---|---|
| S6-01 | **Persona file** `config/persona.yaml`: name, voice, values, disagreement style, language preference, never-do list. Versioned in git, loaded per turn, replaces style text in `prompts.py`. Settings page shows it read-only, with a "last changed" commit | Changing a line changes replies in a scripted test; invalid YAML refuses to load with a clear error |
| S6-02 | **Context assembler** `app/agent/context.py`: one function builds the system context from persona, session history, memory, episodes (S9) and pack passages (S8), each with a source label, age and a character cap. Replaces the string concatenation in `orchestrator.py` | Caps enforced; every item labelled; private items excluded for `public-only` providers (S4-02) |
| S6-03 | **Evidence record.** The runner keeps each tool output as an evidence item `{tool, args, output_excerpt, source_url?, at}`; the API returns `sources[]` with the reply | Sources appear for tool-backed answers; none invented |
| S6-04 | **Verify step.** After drafting, a cheap check pass (fast model, structured output) lists factual claims and marks each `supported / model-knowledge / unsupported` against the evidence. Unsupported claims are removed or reworded as uncertain. Skipped for small talk. Logged in telemetry | Scripted test: an injected unsupported number is removed; a supported one stays |
| S6-05 | **`python.run` node tool** on the sandbox node (`untrusted_ok`): no network, 10 s CPU, 256 MB memory, temp directory, stdout only; `pandas`/`numpy` available. Policy INTERNAL_WRITE (local compute); refused when no sandbox node exists. Chat ladder: "use python.run for any arithmetic beyond trivial" | Compound-interest case exact; no-network enforced; refused without a node |
| S6-06 | **IST everywhere** in replies, tool outputs and UI timestamps; stored times stay UTC | Tests at a UTC date boundary |
| S6-07 | **Evaluation harness** EVL-001 and EVL-003 from Sprint 11: case schema, validator in CI, runner with budget and dry run. Sets are written in S17 | Validator in CI; dry-run budget stop |

**Gate:** 2.3.

---

### S7 — Web search and browser

Sprint 09 in full: WEB-002 to WEB-006. WEB-001 was done in S1-05; verify it and add readable-text extraction and structured evidence. [OWNER]: SearXNG deployment on EC2 bound to localhost; Playwright node setup on the sandbox machine.

**Gate:** 2.3 plus node end-to-end with `browser.read` against a fixture site.

---

### S8 — Knowledge packs

Sprint 10 in full: KNW-001 to KNW-006. Storage rule from the free-tier plan: pack tables live in a SQLite file on EC2 (`JARVIS_KNOWLEDGE_DB_PATH`), not Neon. The dual-dialect full-text code still passes on Postgres in CI. The offline Wikipedia reference waits for the home server unless EC2 disk is checked [OWNER].

[OWNER]: the repository list and the agency, content and e-commerce documents.

**Gate:** 2.3 plus measured search latency recorded.

---

### S9 — Continuity and initiative

New detail (master plan Sprint 13):

| ID | Work | Acceptance |
|---|---|---|
| S9-01 | **Episodes** table: `episode_id, period (day/week), started_at, ended_at, summary, source_turn_ids, source_mission_ids, confidence, superseded_by`. Nightly job (IST 02:00) summarises the day's turns and missions with the fast model, then weekly roll-ups. Idempotent per period | Re-running a night creates no duplicate; deleting a source turn marks the episode for re-consolidation |
| S9-02 | `episodes.search` tool (READ) and context assembler inclusion | "What did we decide last week about X?" cites the episode and its source |
| S9-03 | **Morning brief** scheduled (IST, configurable): sections are trading (existing), world (S5-06), todos (next one per active track), devices (battery and offline machines), last mood. Delivered to the app inbox and Telegram, once per day | Two scheduler ticks on the same day deliver once; an unavailable section says so |
| S9-04 | **One thread across clients.** `session_id` becomes per-person-per-day, shared by web, iOS, Telegram and watch (an explicit "new conversation" still starts fresh). Each turn records its channel | A Telegram turn is visible as history in the web app; tests per channel |
| S9-05 | **Correction reasons on feedback**: thumbs-down asks for a reason (wrong fact / outdated / wrong tool / tone / other), stored on the trajectory | Export includes reasons |

**Gate:** 2.3.

---

### S10 — UI revamp: Ambient and Command modes

**Source:** `Dhruv_AI_Continuity_Memory_Codex_Handoff.md` §2 ("finalized, do not ask again") and §7.

**Constraints:**
- Evolve the existing vanilla PWA (`app/static/`: `index.html` 261 lines, `app.js` 1,438, `styles.css` 548, `sw.js`). **No framework and no build step.**
- Keep backend contracts.
- Desktop and mobile in parallel.
- Real data only: no fake metrics or status lights.

**Visual direction:**
- Premium, restrained JARVIS look: graphite surfaces, smoked glass, brushed titanium, subtle dynamic glow.
- Clarity and task status dominate; no noisy sci-fi decoration.

**Two modes on one engine:**
- **Ambient:** a floating AI core, voice-first and contextual.
- **Command:** a hybrid operations dashboard with left navigation, a central workspace and an optional right inspector.

Both share sessions, missions, permissions, memory and conversations.

| ID | Work | Acceptance |
|---|---|---|
| UI-01 | **Design tokens.** Reorganise `styles.css` around CSS variables: surfaces (graphite 900–600), glass (blur and opacity), titanium edges, accent glow (one hue plus states: ok/warn/danger/info), type scale, spacing, radius, motion durations. `prefers-reduced-motion` disables glow animation; contrast meets WCAG AA | Contrast check script passes; reduced-motion verified in a UI test |
| UI-02 | **App shell modules.** Split `app.js` into ES modules without a build step (`<script type="module">`): `api.js`, `state.js`, `router.js`, `modes/ambient.js`, `modes/command.js`, `pages/*.js`, `components/*.js`. Behaviour unchanged first, in its own commit | Existing UI tests pass before any visual change |
| UI-03 | **Mode switch.** Toggle in the header plus a keyboard shortcut (`Ctrl/Cmd+J`); persisted per device (`localStorage`); deep-linkable (`#ambient`, `#command/<page>`). Switching keeps the conversation, scroll position and the in-flight request | UI test: send in Command, switch, reply visible in Ambient |
| UI-04 | **Command mode layout.** Left nav regrouped: Command (Overview, Assistant), Workspace (Missions, Todos, Memory, Knowledge), Operations (Approvals, Alerts & health, Fleet & devices, World), System (Agents & Skills, AI gateway, Agency, Insights, Settings). Central workspace. **Right inspector**, collapsible: for the selected reply it shows sources, tools used, provider/model, escalation and verification result; for a mission, its live timeline; for an approval, the exact calls | Inspector shows real `sources[]` (S6-03) for a fixture reply |
| UI-05 | **Ambient mode.** Floating core (canvas or SVG orb) with states `idle · listening · thinking · speaking · needs-approval · offline`, driven by real events (WebSocket, request lifecycle). Push-to-talk in the browser (Web Speech API where available, else text). Up to three contextual cards from real data: next todo, pending approval, a stale device or failed watcher. Minimal chrome; the reply is spoken (speech synthesis) and shown as text | State changes follow fixture events in a UI test; no card appears without backing data |
| UI-06 | **Markdown replies, safely.** Render a safe subset of Markdown (bold, italics, lists, code, links, tables) with HTML escaping first. Today's replies show raw `**`, as in the 1 Dec screenshots | XSS fixture (`<img onerror>`) renders inert; lists render |
| UI-07 | **Reply metadata row.** Provider · model · latency · "escalated" · "verified" · tools; thumbs with correction reasons (S9-05) | Fixture reply shows all fields |
| UI-08 | **Mission timeline** (handoff AGT-003, INT-003): from `/missions/{id}/messages`, show tasks, agent per task, tool calls, approvals, evidence, retries and outcome; live via WebSocket | Fixture mission renders every message type |
| UI-09 | **Approvals.** Cards show the exact call or batch (S4-06), risk, expiry countdown, mission link; approve/deny; Face ID stays on iOS | Approve from UI consumes the exact approval in a test |
| UI-10 | **Agents & Skills Centre** (handoff §7): agent profiles from `/api/v1/agents` (tools, capabilities, budgets, model preference); tools with risk/policy; skill requests backlog (`/api/v1/skill-requests`, status changes); procedures library (S16); per-agent evidence metrics from telemetry (success, failures, latency, cost), with an empty state until data exists | No metric shown without a backing query; empty states tested |
| UI-11 | **Knowledge and memory.** Memory candidates review queue (S4-03); packs health and re-ingest (S8 KNW-006); episodes list (S9) | Accept/reject from UI updates search in a test |
| UI-12 | **Fleet.** Nodes, capabilities, connected state, last seen; direct dispatch with the S1-03 confirm dialog for delete/overwrite; watchers with status and pause | Confirm dialog required in the UI test |
| UI-13 | **World page.** Events list and country heat from `news.world` / snapshots (S5), feed age prominent, stale banner; links to sources | Stale fixture shows the banner |
| UI-14 | **Profiles** (Work · Personal · Development): view filters only (which todo tracks, packs and widgets show). They never change identity, memory scope or permissions (handoff §2) | Switching profile changes no API permission; test asserts identical tool grants |
| UI-15 | **Scorecard** under Insights (S17 EVL-004) | Renders from stored runs |
| UI-16 | **Mobile parity.** Every page usable at 375 px: nav becomes a bottom sheet, inspector becomes a slide-over, Ambient is full screen. PWA: bump the `sw.js` cache version; offline shell shows "offline" honestly | UI tests at 375×812 and 1440×900 |
| UI-17 | **Polish:** loading, empty and error states on every page; IST timestamps (S6-06); keyboard navigation and visible focus; consistent icon set (replace mixed glyphs); toasts for background events; `aria-live` for streamed replies; remove dead links | Accessibility check (axe via Playwright) has no serious violations |
| UI-18 | **UI test harness.** `tests/ui/` with `pytest-playwright`: starts the app on a temp database with seeded fixtures and a scripted engine; covers UI-03 to UI-17; screenshots saved as CI artefacts. Add a `test-ui` job to CI | Runs headless in CI |

**Gate:** 2.3 plus `pytest tests/ui -q` at both viewport sizes. [OWNER]: Dhruv reviews the screenshots and records "approved" or change notes in the ledger.

---

### S11 — Code workshop

New detail (master plan Sprint 14, from `SPRINT-PROJECT-WORKSHOP.md`):

| ID | Work | Acceptance |
|---|---|---|
| S11-01 | Workspace store: a mission-scoped clone on the sandbox node under its root; read-only GitHub access by default; deleted when the mission ends unless kept | Clone refused outside the root; cleanup tested |
| S11-02 | `repo.inspect` (tree, file read, grep) and `repo.test` (runs the repository's documented test command with time and memory caps) | Fixture repository: tests run and the result is reported |
| S11-03 | `repo.patch`: the agent proposes a unified diff; the tool applies it in the workspace and re-runs tests; returns the diff and the result. **Never pushes or opens PRs** (scope rule from the handoff) | Diff plus green tests for a seeded bug |
| S11-04 | `engineer` agent YAML (tools: repo.*, knowledge.search code pack, python.run); bounded repair loop of at most 3 patch attempts | Scripted mission fixes the seeded bug within 3 attempts or reports failure honestly |
| S11-05 | UI: workspace view with file tree, diff viewer and test output in the mission inspector | UI test |

**Gate:** 2.3 plus node end-to-end with a fixture repository.

---

### S12 — Business skills

| ID | Work | Acceptance |
|---|---|---|
| S12-01 | Read-only `agency.*` tools over the existing `agency/` stores: clients, projects, deliverables, content calendar, estimates. The review notes 15 of 28 entities lack stores; tools cover only implemented ones and say so | Isolation tests stay green; tools refuse writes |
| S12-02 | `agency` agent YAML plus planner roster entry | Scripted mission answers "what's due this week for brand X" from fixtures |
| S12-03 | Content drafting: `content.draft(brief, channel)` uses the persona brand voice and content pack examples; drafts saved as reviewable items, never published | Draft saved and linked; nothing posted |
| S12-04 | E-commerce: answers from its pack; store integrations only after [OWNER] names a platform | Pack-cited answer in a scripted test |

**Gate:** 2.3.

---

### S13 — Documents to action with DocAI

Master plan Sprint 17 in full. **Prerequisite:** DocAI P2 extraction in `~/personal/ocr` [external].

| ID | Work | Acceptance |
|---|---|---|
| S13-01 | `POST /api/v1/documents` upload (PWA and iOS), private by default, stored under the upload root (S1-10), delete endpoint | Size and type limits; delete removes the file and its derived rows |
| S13-02 | DocAI adapter rewritten for `POST /api/documents`, polling parse status, then reading extracted fields with confidence and page; tenant API key from secrets | Contract tests against DocAI fixtures |
| S13-03 | Review UI for low-confidence fields; corrections stored as labelled examples (DocAI dataset) | Correction saved with document and field reference |
| S13-04 | Computation in `python.run` (S6-05): totals, month-on-month, averages | Exact figures for a fixture set of three slips |
| S13-05 | Placeholder drafting: the model writes a mail with `{field}` placeholders; Jarvis fills the values locally; the provider never receives the figures (asserted in a test by inspecting the outgoing request) | No salary value in the captured provider request |
| S13-06 | Dataset loop with per-document consent: DocAI corrections export; (AI draft, final mail, rating) pairs export; both redacted; holdout-safe (S17) | Export refuses unconsented and holdout items |
| S13-07 | `documents` agent YAML and chat path ("summarise these slips and draft a mail to …") | End-to-end scripted test from upload to draft |

**Gate:** 2.3 plus DocAI contract tests.

---

### S14 — Mail and calendar

Master plan Sprint 19. [OWNER]: the mail server per `MAIL-SERVER-PLAN.md` (self-hosted, free), credentials, DNS.

| ID | Work |
|---|---|
| S14-01 | IMAP read/search tool (READ) with a mailbox allowlist; message bodies treated as untrusted evidence |
| S14-02 | `mail.send` DANGEROUS: one approval covers the exact recipients, subject and body hash; S13 drafts can be sent |
| S14-03 | Calendar read (CalDAV or the provider Dhruv uses) and `calendar.create` on approval |
| S14-04 | Morning brief adds today's calendar |

**Gate:** 2.3 plus fixture IMAP/SMTP servers on localhost.

---

### S15 — Voice and presence

From Sprints 02 and 03 and the Watch4 map. All device steps are [OWNER] builds.

| ID | Work |
|---|---|
| S15-01 | iPhone voice V1 (Sprint 02): push-to-talk screen, Speech framework transcription, `AVSpeechSynthesizer` replies, interruption handling, no raw audio kept |
| S15-02 | iPhone: Ambient-style voice screen matching UI-05 states |
| S15-03 | Watch (`android/wear`): harden the existing voice shell; show approval prompts; health signals only after an explicit opt-in design |
| S15-04 | Android phone client: chat, voice and device reports via the same API (new `android/app` module) |
| S15-05 | Device check-ins from the watch and Android feed `devices.status` |
| S15-06 | Device test checklists in `docs/testing/DEVICES.md`; results recorded in the ledger |

**Gate:** 2.3 plus API contract tests (`tests/test_ios_contract.py` extended for voice fields). [OWNER] device checklists.

---

### S16 — Procedures and the Agent & Skills Centre backend

From master plan Sprint 18 and the handoff §6 and §8–9. Handoff backlog IDs SKL-001 to 007 become PROC-01 to 07 here, to avoid clashing with Sprint 08's SKL tickets.

| ID | Work |
|---|---|
| PROC-01 | Procedure schema compatible with agent YAML: id, version, inputs, outputs, allowed agents, required tools, approvals, verification criteria, provenance. Stored in the database with history |
| PROC-02 | Registry and discovery: the planner sees procedures matching a goal; a procedure never grants permissions (each run re-checks) |
| PROC-03 | Execution through `MissionScheduler` only |
| PROC-04 | Proposal from a successful mission ("save as procedure?"); human review before publishing; never auto-published |
| PROC-05 | Versioning and rollback |
| PROC-06 | Reliability metrics per procedure from real runs |
| PROC-07 | Independent verification for missions (handoff INT-001): an optional `reviewer` agent checks a mission's final output against its evidence before COMPLETED |
| PROC-08 | Local model benchmark on the home server when it exists (Sprint 07 runway); [OWNER] hardware |

**Gate:** 2.3.

---

### S17 — Evaluations, scorecard and fine-tune gate

Sprint 11 EVL-002, EVL-004 and EVL-005 (EVL-001/003 were done in S6-07).

- **Languages** (owner decision): English, Hindi, Gujarati, Marathi, Hinglish, Japanese.
- **[OWNER]** at least 10 questions per domain written by Dhruv, review of drafted cases, and the token budget for runs.

**Gate:** one full Jarvis run and one frontier baseline run stored; scorecard rendered (UI-15); per-domain fine-tune recommendation written.

---

### S18 — Final verification and review package

| ID | Work |
|---|---|
| S18-01 | Full gate on both databases, UI tests, node end-to-end, contract tests in all repositories |
| S18-02 | `[OWNER]` live staging smoke (`skill_smoke.py --live`) with real keys, engines, node and browser |
| S18-03 | `[OWNER]` the `CI-CD-EC2.md` §8 verification table filled in |
| S18-04 | Update `docs/brain/SKILLS-CATALOG.md` "Today" column from evidence; update `docs/MASTER-PLAN.md` milestone table and timeline; update `CLAUDE.md` "Current state" (test count, what shipped) |
| S18-05 | Write `docs/sprints/ALL-IN-ONE-REVIEW.md` (below) |
| S18-06 | Open the PR `build/all-in-one → main` with the review document as its description. Do not merge. |

**`ALL-IN-ONE-REVIEW.md` must contain:**

1. **What shipped**, per stage, with ledger links and tag names, so Dhruv can review stage by stage with `git diff stage/S<n-1>-done..stage/S<n>-done`.
2. **Decisions added** to `DECISIONS.md` (IDs and one-line summary).
3. **Test evidence:** counts per layer, both databases, skipped tests with reasons.
4. **Still blocked:** every `blocked-owner` / `blocked-external` item with the exact next action.
5. **Risks:** schema changes and rollback safety, new external dependencies, free-tier limits touched, security-sensitive files changed.
6. **Deploy plan:** tag name, data migrations (work tasks → todos), env variables to add on EC2, rollback steps.
7. **Catalog diff:** skills that moved status, with evidence.

---

## 4. Owner checklist (everything Cursor cannot do)

| When | What |
|---|---|
| S0 | Run the live smoke (S0-05) |
| S1 | Decide on the S1-only PR; IMDSv2 (S1-12) |
| S3 | AWS role and instance profile, GitHub environments and variables, staging env file, nginx staging route, scheduler on, backup drill |
| S4 | Gemini deep model and cap; provider privacy classes |
| S5 | Engine tokens on staging; NSE deployment location; merges in the crypto and NSE repositories |
| S7 | SearXNG on EC2; Playwright on the sandbox node |
| S8 | Repository list and business documents; disk check for offline Wikipedia |
| S10 | Screenshot review of both modes |
| S12 | E-commerce platform, if any |
| S13 | DocAI P2 merged; per-document consent |
| S14 | Mail server, DNS and credentials |
| S15 | Xcode, Android Studio builds and device checklists |
| S16 | Home server hardware for the local model |
| S17 | Owner-written questions and evaluation budget |
| S18 | Live staging smoke; pipeline verification; final review and merge |

---

## 5. Kickoff prompt for Cursor

> Execute `docs/sprints/CURSOR-SPRINT-ALL-IN-ONE.md` in the `dhruv-ai` repository. Read it fully, then `CLAUDE.md`, `docs/DECISIONS.md`, `docs/MASTER-PLAN.md` and the ledger `docs/sprints/ALL-IN-ONE-LEDGER.md` if it exists. If the ledger exists, resume at the first ticket that is not done and not blocked; otherwise start at S0-01.
>
> Rules:
> - Never reset, clean or switch away from uncommitted work; never touch the nested `dhruv-ai/` clone.
> - Work on `build/all-in-one`; one commit per ticket (`<ID>: <summary>`, no co-author lines); tag `stage/S<n>-done` only after the stage gate passes on SQLite and Postgres.
> - Every fix starts with a failing test; tests never use the network or spend tokens.
> - Record each new decision in `docs/DECISIONS.md` before the code that depends on it.
> - For `[OWNER]` steps, do everything else, mark the ledger `blocked-owner` with the exact need, and continue.
> - Never deploy, change AWS/GitHub settings, or create secrets.
> - UI work keeps the vanilla PWA with no build step and shows only real backend data.
> - Update the ledger after every ticket. At the end, produce `docs/sprints/ALL-IN-ONE-REVIEW.md` and open the PR without merging.
>
> When S1's gate passes, tell me so I can decide whether to merge S1 alone first.
