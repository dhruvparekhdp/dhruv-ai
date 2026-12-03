# Cursor Development Marathon — build the major chunk now

**Status:** Ready, 1 Dec 2026 (14:45 IST) · **Duration:** 2–3 days, parallel agents  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md), **plus the marathon rules below, which override "stop at owner steps"**  
**Goal:** Finish the development of every ticket that can be fully built and tested on this Mac, without AWS, devices or live keys. That covers Jarvis **and** the three sibling repositories on this machine:
- `~/personal/Tennis-bet/crypto-signal-engine`;
- `~/personal/nse`;
- `~/personal/ocr`.

Integration (merging to `main`, deploying, live checks) comes after, with Dhruv.

## Why this exists

The first pass ("Foundations", "Wave", "41–44" reports in `docs/sprints/reports/`) delivered **one starter ticket per sprint**. Most sprints are about 5–10% built. That was useful scaffolding, but this marathon is the build-out.

**Known problems to fix in Phase 0:**
- **Two stacks of PRs** contain overlapping work: episodes and the daily brief exist both in `cursor/*` (#31–#34) and in `sprint/next-wave`.
- **#34** fails lint and tests.
- **Decision IDs collide:** stack A uses D-044 and D-045; stack B and the plans use D-041 to D-051.
- **Postgres has never been run.**
- **Several "starts" are not wired in:**
  - the context assembler is not called from chat;
  - `check_permission` ignores the policy table;
  - the planner still flattens cycles;
  - IST formatting is not applied.

## Marathon rules

1. **Finish tickets, don't start them.** A ticket is `done` only when **every acceptance criterion in its sprint document is met with tests**. No placeholders that look like features; no functions that return fixed values for real data.
2. **Owner-dependent parts are built against fixtures, then marked `done-local`.** Where a ticket needs a live system (engine on EC2, AWS, a device, a real key), build all of the code plus a realistic fixture or mock server, and test it fully. The ledger then says `done-local` plus the exact live step left, for example "point `CRYPTO_ENGINE_BASE_URL` at loopback on EC2 and run the contract test". Never mark `done` without the live check.
3. **Volume is expected.** Each workstream below is several engineering days. Keep going until every listed ticket is `done` or `done-local`, then take the next workstream's leftover tickets.
4. **Both databases.** Postgres must run locally (Phase 0, P0-3). Every storage ticket passes both.
5. **Engines stay authoritative and offline.** Work in the sibling repositories happens on their own `marathon/jarvis` branch with their own test suites. Never deploy, never use real exchange or broker keys, never place a real order. Sandboxes and mocks only.
6. **No duplicate implementations.** If something already exists on another branch, consolidate; don't rebuild.
7. **Ledger.** `docs/sprints/MARATHON-LEDGER.md` lists every ticket ID with status, branch, commit, tests and the remaining live step. Update it after every ticket.

## Phase 0 — one agent, must finish first (about half a day)

| ID | Work | Done when |
|---|---|---|
| P0-1 | **Consolidate the two stacks.** *(Done on `dev/marathon` at `221a89f`.)* | One line of history; `make check` green |
| P0-1b | **Reconcile duplicate `episodes` and `memory_candidates` schemas (`SB-01`).** `app/brain/episodes.py` vs `app/continuity/episodes.py` and `app/brain/candidates.py` vs `app/continuity/candidates.py` define incompatible `CREATE TABLE IF NOT EXISTS` schemas. Consolidate onto canonical schemas with additive migrations (`Sprint 45 SB-01`). | `init_db()` succeeds in any order on SQLite & Postgres 16 |
| P0-2 | **Decision log renumbering.** Make IDs unique and sequential in `docs/DECISIONS.md`; update every reference (code comments, docs, plan files) with a mapping table at the top of the log | `rg "D-0[0-9]{2}"` references all resolve; no duplicate headings (test) |
| P0-3 | **Postgres locally.** [OWNER, 5 minutes] `brew install postgresql@16 && brew services start postgresql@16 && createuser -s jarvis && createdb -O jarvis jarvis_test`. Then run the full suite with `JARVIS_TEST_DATABASE_URL=postgresql://jarvis@localhost:5432/jarvis_test` and fix every Postgres failure | Both databases green; counts in the ledger |
| P0-4 | **Split `app/main.py`** into `app/api/<tag>.py` routers (Sprint 21 OPS-09). Mechanical, with `/openapi.json` byte-identical. Doing it now removes most merge conflicts between workstreams | OpenAPI identical (test); suite green |
| P0-5 | **Wire the starters.** Call the context assembler from the chat turn (GRD-02); IST formatting applied to every person-facing time (GRD-07); planner re-plan-once instead of flattening (PLN-03), updating the old test intentionally with a decision note | The tests prove each is live in the real path |
| P0-6 | Create `MARATHON-LEDGER.md` with every ticket ID from the workstreams below | — |

Push `dev/marathon`. Workstreams branch from it as `dev/w<N>-<name>` and merge back into `dev/marathon` (rebase first, gate green) **at least twice a day**, so others pick up changes early.

## Phase 1 — parallel workstreams

Each workstream **owns** the listed paths. Touching another workstream's paths is allowed only for small, clearly needed glue (registering a tool, adding a route include); say so in the commit.

### W1 — Trust, nodes and execution

**Owns:** `nodes/pc/`, `app/tools/node/`, `app/nodes/`, `app/tools/registry.py`, `app/tools/policy.py`, `app/tools/executor.py`, `app/permissions/`, `tests/e2e/`.

| Tickets | Source |
|---|---|
| SKL-001 complete (default-deny, argv only, metacharacters refused, inside roots, relative paths, overwrite approval, credentials path, dispatch audit and confirm) and S1-13 live-node bypass end-to-end test | Sprint 08, all-in-one S1 |
| PCC-02 to PCC-06, PCC-09: policy enforcement through the table, step-up, second confirmation, policy change API, simulator, unified audit, generated permission matrix | Sprint 40 |
| GRD-05 `python.run` node tool and worker (resource limits; no network via `unshare -n` on Linux; on macOS refuse network-required isolation and run the tests in Linux CI) | Sprint 12 |
| HS-04 Ollama engine with tools and think-stripping | Sprint 23 |
| FLT-02 fleet kill switch, FLT-03 wake-on-LAN packet code, FLT-04 central node logs | Sprint 31 |
| WKS-01 to WKS-06 workshop node tools (inspect, test, patch, engineer agent, patch hand-off) against a local fixture repository | Sprint 14 |
| RJ-02, RJ-03 research node runner (worktrees, argv jobs, limits, artefacts) | Sprint 43 |

### W2 — Brain and chat

**Owns:** `app/agent/`, `app/brain/`, `app/continuity/`, `app/memory/`, `app/vault/`, `app/tools/cloud/vault.py`, `app/agents/definitions/`, `config/persona.yaml`, `app/schedule/` (brain jobs).

| Tickets | Source |
|---|---|
| GRD-03 evidence and `sources[]`; GRD-04 verify step in the real chat path; GRD-06 router clean-up | Sprint 12 |
| BRN-002 deep model config and validation (fixture list-models endpoints); BRN-008 provider roles, privacy classes, 429 cooldown, OpenRouter as an OpenAI-compatible fixture | Sprint 08 |
| SKL-004 memory proposals end to end; SKL-005 todos merge plus chat tools plus reminders; SKL-006 watchers API and status tool; SKL-007 mission honesty; SKL-008 approval batches; SKL-009 every integration in health with registered adapters and circuit state | Sprint 08 |
| CON-02 episode search; CON-05 one thread across clients; CON-06 mood in context; CON-07 feedback reasons (consolidated with stack A's versions) | Sprint 13 |
| PLN-01 to PLN-06 planner: typed briefs, validation, cross-department, planner eval cases | Sprint 25 |
| SPD-01 to SPD-03, SPD-06: SSE streaming with a verify revision event, provider streaming, skip work, prompt-size budgets | Sprint 27 |
| **SB-02 to SB-09** (record `D-058`–`D-060` first): Knowledge Vault (`Dhruv-Vault/`, FTS5/tsvector + RRF), document ingestion, Memory v2 (`category`, `importance`, `disputed`), Memory Graph (`knowledge_links`), governed `vault.*` / `project.context` / `source.resolve` tools, Vault/Graph HTTP APIs + `app/privacy/` erase integration, Personal Asset Repository (`assets`). Leave `SB-10` as owner steps. | Sprint 45 |

### W3 — Knowledge, datasets and evaluation

**Owns:** `app/knowledge/`, `evals/`, `scripts/datasets/`, `scripts/skill_smoke.py`, `data/registry/`.

| Tickets | Source |
|---|---|
| KNW-002 to KNW-006: manifests and ingestion (with secret quarantine) over **this repository's docs and code and the three sibling repositories' docs** as the `code` and `trading` packs; search tool; health API | Sprint 10 |
| DAT-01 to DAT-07: registry with pinned revisions, fetch script (fixture Hub), reference-pack ingestion from fixture parquet, benchmark converters with fixture samples, bake-off runner (scripted providers) | Sprint 24 |
| EVL-002 to EVL-005: drafted case sets per domain **marked `reviewed: false`** for Dhruv; runner with budget and resume; grader; scorecard storage and API; parity rule; fine-tune-gate report generator | Sprint 11 |
| SKL-012 skill smoke (offline mode in CI; live mode ready) | Sprint 08 |

### W4 — Trading inside Jarvis

**Owns:** `app/trading/` (new), `app/analytics/`, `app/adapters/trading/`, `app/adapters/world.py`, `app/tools/cloud/trading*.py`, `app/projects/`.

Built against **fixture engines**: aiohttp test servers that implement trading-v1, control-v1 and jobs-v1 exactly as W5 builds them in the real engines. Share the contract fixtures.

| Tickets | Source |
|---|---|
| BRN-004 to BRN-006 world adapter, `news.world`, `news.changes`, snapshots, briefing world section | Sprint 08 |
| SKL-003 Jarvis side and D-044 trading reads policy; TRD-01 to TRD-06 (portfolio answers, signal explain, alerts wired, risk view, changes) | Sprints 08, 26 |
| PRJ-02 to PRJ-04, PRJ-06, PRJ-07 (project registry, ops-node tools against a fixture node, deploys and drift with fixture GitHub API, Projects chat tools, alerts) | Sprint 33 |
| CRY-05, CRY-07, NSE-06, NSE-07 (Jarvis tools, Telegram `/kill crypto\|nse\|all`, market hours) | Sprints 34, 35 |
| RSK-02 to RSK-07 complete (snapshot, every check, verdict, narration, `trade.analyze` in chat, cases) | Sprint 36 |
| TPX-02 to TPX-09 complete for paper against the fixture engines | Sprint 37 |
| STR-02 to STR-05 complete; MKW-01, MKW-03, MKW-05, MKW-06, MKW-08 | Sprints 41, 42 |
| RJ-04 to RJ-09, RJ-11 (queue, batches, normalised results, combined report with robustness and overfitting, chat planning, test-suite jobs, schedule) | Sprint 43 |
| COV-02 Jarvis coverage gate; LIV-01 to LIV-03, LIV-05, LIV-07 code paths with mocks (live stays refused by policy and engine) | Sprints 44, 38 |

### W5 — Engines (sibling repositories, local only)

**Owns:** branches `marathon/jarvis` in `~/personal/Tennis-bet/crypto-signal-engine` (use this checkout, **not** the duplicate `cse-channel-feed`), `~/personal/nse` and `~/personal/ocr`. Each repository's own test suite must pass. **Never deploy, never use real keys, never place real orders.**

| Repository | Tickets |
|---|---|
| Crypto | PRJ-01 (auth on all `/api/*` reads except `/health`; bind address from settings), PRJ-05 `/version`, CRY-01 to CRY-04 (trading-v1, account, control-v1 risk-reducing actions plus `dry_run`, control state), CRY-08 go-live checklist, BRN-003 world feed v1 with token, BRN-007 code parts (new RSS sources behind config, taxonomy enum, country gazetteer, quality measurement script), STR-01, STR-06, TPX-04 paper `execute`, MKW-04 advisories with the engine's own decision policy and tests, RJ-01 `jarvis-jobs.yaml` covering every script listed in Sprint 43 with smoke tests, COV-01 inventory script, COV-03 and COV-04 settings, collectors and simulator through control-v1 |
| NSE | NSE-01 diagnosis script (read-only), PRJ-05, NSE-02 to NSE-05, STR-01, STR-06, TPX-04, MKW-04, RJ-01, COV-01, COV-03, COV-04, NSE-08 live `execute` refusal paths |
| DocAI | OCR-01 Dockerfile and compose, OCR-02 CI plus a deploy workflow file (inert until secrets exist), OCR-03 tenant CLI, OCR-04 backup and retention scripts, DOC-03 `salary_slip` schema plus the corrections endpoint, `/version` |

### W6 — UI revamp and every page

**Owns:** `app/static/`, `tests/ui/`.

| Tickets | Source |
|---|---|
| UI-01 to UI-18 complete (tokens, ES modules, mode switch, Command layout with inspector, Ambient orb and voice, safe Markdown with evidence links, reply metadata, mission timeline, approvals, Agents & Skills Centre, knowledge and memory review, fleet, world, profiles, scorecard, mobile parity, polish, Playwright suite in CI) | Sprint 22 |
| PCC-07 Permission Control Center page (all ten sections) | Sprint 40 |
| Trading pages: control panel (CRY-06), Trading Activity (TPX-07), risk report card (RSK-06), strategy review (STR-07), market watch (MKW-07), research queue and report viewer (RJ-10), live dashboard (LIV-06, showing "live disabled" honestly) | Sprints 34, 36–38, 41–43 |
| Projects page (PRJ-06) and coverage page (COV-09); Data page (PRV-06); documents review (DOC-04) | Sprints 33, 44, 28, 17 |

Use the fixture servers from W4 for UI tests. Real data only; empty states where data does not exist.

### W7 — Agency and business

**Owns:** `agency/`, `app/tools/cloud/agency*.py`, `app/tools/cloud/content*.py`.

| Tickets | Source |
|---|---|
| AGS-01 to AGS-09: all 15 missing entities with store, router, migrations only where tables are missing, isolation tests on both databases, `Decimal` money, demo seed, docs; AGS-10 coverage test with zero exemptions | Sprint 32 |
| BIZ-01 to BIZ-05, BIZ-07: agency read tools, `marketing` agent, `content.draft`, `content.plan`, e-commerce pack answers, cases | Sprint 15 |

### W8 — Documents, mail, privacy, import, health

**Owns:** `app/documents/`, `app/mail/`, `app/privacy/`, `app/imports/`, `app/health/`.

| Tickets | Source |
|---|---|
| DOC-01, DOC-02 (against W5's DocAI contract fixtures), DOC-04 backend, DOC-07, DOC-08 | Sprint 17 |
| MAIL-01 to MAIL-05 with fixture IMAP, SMTP and CalDAV servers on localhost | Sprint 19 |
| PRV-01, PRV-03, PRV-05 (inventory, delete everywhere with preview and cascade, outbound log) | Sprint 28 |
| IMP-02 to IMP-07 with fixture ChatGPT and Claude exports (synthetic) | Sprint 29 |
| HLT-01, HLT-03 API, HLT-04 to HLT-06 backend (no device code) | Sprint 30 |
| VOC-05 Telegram voice notes with a fixture speech-to-text server | Sprint 16 |

### W9 — Operations and CI/CD files

**Owns:** `.github/`, `deploy/`, `app/core/db.py`, `app/core/monitoring*`, `scripts/backup*`.

| Tickets | Source |
|---|---|
| OPS-01 CI with Postgres job, `ci-ok`, UI test job, security-regression job | Sprint 21 |
| OPS-02 deploy workflow plus `deploy/ec2/deploy.sh` plus staging and nginx examples plus script tests (inert until Dhruv sets AWS and GitHub up) | Sprint 21, `CI-CD-EC2.md` |
| OPS-04 Postgres pool; OPS-05 mission resume after restart; OPS-06 node loss; OPS-07 monitoring self-checks; OPS-08 backup scripts; OPS-11 `SETUP-EC2.md` rewrite | Sprint 21 |
| HS-01, HS-02, HS-07, HS-08 home-server files and checks; FLT-07 Ansible baseline with `ansible-lint` and a container dry run in CI | Sprints 23, 31 |

### W10 — Security closure and quality

**Owns:** `tests/security/`, `docs/audit/`, `docs/architecture/`.

| Tickets | Source |
|---|---|
| SEC-09 to SEC-11 (regression suite, external review closure record, hygiene: gitleaks full history, `pip-audit` clean or documented) | Sprint 20 |
| A **test-quality pass** over everything merged into `dev/marathon`: remove tests that only assert a constant, add negative tests for every permission boundary, and add property tests for money and currency handling | — |
| Keep `docs/brain/SKILLS-CATALOG.md` current from evidence as workstreams merge | — |

## Phase 2 — close-out (one agent)

1. **Gate.** Merge all workstreams into `dev/marathon`. Run the full gate: both databases, UI tests, node end-to-end, security regression, skill smoke offline, and each sibling repository's suite.
2. **Report.** Write `docs/sprints/reports/MARATHON-REPORT.md`:
   - per ticket: `done` or `done-local` (with the exact live step), and the tests;
   - decisions added;
   - risks;
   - the integration checklist for Dhruv: merge order, env variables, owner steps.
3. **PRs.** Open the PRs: `dev/marathon → main`, and `marathon/jarvis → main` in each sibling repository. **Do not merge. Do not deploy.**

## How to run it in Cursor (to use the credits well)

1. **Start Phase 0** with one agent, on the strongest model. Kickoff:

   > Execute Phase 0 of `docs/sprints/CURSOR-MARATHON.md`. Follow the marathon rules over the "stop at owner steps" rule. Ask me only for P0-3's Postgres install. Push `dev/marathon` when the gate is green on both databases.

2. **When Phase 0 is pushed, start up to 10 agents in parallel,** one per workstream. Each gets:

   > Execute workstream W<N> of `docs/sprints/CURSOR-MARATHON.md` on branch `dev/w<N>-<name>` from `dev/marathon`. Read the referenced sprint documents for each ticket's acceptance criteria. Finish tickets fully (or `done-local` with fixtures) per the marathon rules; touch only your owned paths except for minimal glue. Rebase and merge into `dev/marathon` at least twice a day after the gate is green. Update `docs/sprints/MARATHON-LEDGER.md` after every ticket. When your list is done, take unfinished tickets from another workstream after noting it in the ledger.

3. **Model choice:** put the strongest models on W1 (trust), W4 (trading) and W2 (brain). Lighter models are fine for W7, W9 and W10.

4. **When the workstreams finish:** run Phase 2.
