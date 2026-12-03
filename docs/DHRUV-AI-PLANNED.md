# Dhruv-AI — Planned Development (0–100)

**Updated:** 4 Dec 2026 · **Purpose:** single plan for all remaining Dhruv-AI development and connected projects. Work is delivered as small PRs into `main`, reviewed and merged one at a time. Do not create a separate sprint markdown for every feature; update these four status files instead.

## Goal

Build a dependable personal AI that can converse naturally, remember approved personal and project context, answer basic questions locally, search the web when current facts are needed, plan and execute approved tasks, and operate Dhruv’s agency and connected projects through real interfaces. Every capability must have a working UI, tests, visible evidence, and truthful success/error states.

“100%” means the scoped product below is implemented, tested, reviewed, merged and released. It does **not** mean training a frontier-scale foundation model from scratch. The practical path is local models plus retrieval, tools, web sources, selective one-time provider escalation for complex requests, and evaluation. Retrieval/indexing must never be described as model-weight training.

## Current source of truth

Verified on this machine on 4 Dec 2026. These are observed git facts, not assumptions.

- `origin/main`: `492f8b7b558531575aa6f67270e0fd11935bc959`, “Fix expired sessions and seed reversible memory POC”, 3 Dec 2026, 12:09 IST.
- Working checkout: `dev/marathon` at `c7bf804c1f752f5a67ce595c0b208492564ac980`. Its dirty and untracked files match [Completed — Pending Merge](DHRUV-AI-COMPLETED-PENDING-MERGE.md) and were not modified by this baseline.
- Local `main`: `8ba215ed2449012f9f1173ae75ba4ece7efee913`, “Stop future commits from carrying Claude attribution lines”. Older than `origin/main`. Do not branch from it.
- PRs #39, #40, #41, #46, #47 and #48 are ancestors of `origin/main`. Exact SHAs are in [Dhruv-AI — Merged](DHRUV-AI-MERGED.md). They were not ported again. There are no open pull requests.
- Sprint 45 is not a prerequisite. The Second Brain vault document is a different note. This file is the S0–S12 spec.
- Python in the project venv: 3.12.14. SQLite suite on `origin/main`: **563 passed**, 1 warning, 401.83s (`pytest -q`). Ruff and mypy baselines match on that same tree. Postgres 16 is **not installed** (`psql` and `brew` are absent), so the Postgres gate is blocked.
- EC2’s running SHA was not read. Deployment stays unverified.

## Baseline evidence (S0)

| Check | Result |
|---|---|
| User files preserved | `git status` on `dev/marathon` after this baseline matches the preserve list |
| #39–#41 already in `origin/main` | `git merge-base --is-ancestor` passed for `3b3d5fe`, `6b3244c`, `725782a` |
| Duplicate open PRs | none |
| SQLite + Python 3.12 | 563 passed on `492f8b7` |
| Postgres 16 | blocked: client and Homebrew are not installed |
| Product features marked complete | none. Automated tests are not owner acceptance |

## 0–100 work plan

The percentages are delivery checkpoints, not claims about current implementation progress. A checkpoint counts only when its acceptance evidence is recorded and the associated PR is merged.

| Checkpoint | Work | Exit criteria |
|---:|---|---|
| 0–5% | **Baseline and source reconciliation.** Reconcile `dev/marathon`, current `origin/main`, local `main`, all dirty/untracked files, PR history, database migrations, CI/deploy state, and the commit EC2 serves. Establish Python 3.12 and repeatable SQLite/Postgres 16 checks. Map every existing plan/ticket once into these four files. | No user work lost; one verified base SHA; no duplicate PRs; unverified work labeled accurately; baseline checks run and recorded. |
| 5–15% | **Security, sessions, operations and CI/CD.** Fix auth/session expiry, health/readiness/version reporting, secrets/log redaction, migrations, backups/restore, rollback, CI gates and auto-deploy from merged `main`. Verify exact deployed SHA. | Auth and health checks pass; CI covers supported DBs; deployment/rollback and restore evidence exists. |
| 15–25% | **Chat and complete UI.** Persistent multi-chat, new chat, rename, groups, transcripts, cross-login/device continuity; inspect all pages and make every primary action real or clearly unavailable; loading/empty/error/retry states, responsive/accessibility, UI automation. | Chats persist across reload/login; every page/action passes its mapped UI test at desktop and mobile sizes. |
| 25–38% | **Memory, imports and knowledge.** Safe Claude/ChatGPT/folder import; preview, parsing, dedupe, quarantine, raw record inspection, progress dashboard, provenance, reversible batch delete; scoped memory search, approved memory, citations, export/retention; multilingual reference packs. | An import is traceable end-to-end and fully undoable; facts are inspectable and scoped; SQLite and Postgres tests pass. |
| 38–50% | **Brain, local-first answers, web search and evaluation.** Useful local answers for basic conversation, English/Hindi/Gujarati/Marathi/Hinglish, simple maths/programming, and Dhruv/project facts; context assembly and evidence checks; self-hosted search broker and safe page fetch; honest “not configured” response; one optional escalation for complex work; eval scorecard and local model/Ollama bake-off on Lenovo. Fine-tune only if evals justify it. | Basic prompts need no provider API and do not create missions; search results are actual source results; no fake citations/completions; benchmark and known limits documented. |
| 50–63% | **Planning, research, browser, code and sandbox.** Typed plans, truthful mission lifecycle, approvals, budgets/retries, background research, browser fetch, project workshop, isolated Python and repository inspect/test/patch with reviewable diffs. | Tool actions are scoped and verified; failures cannot be reported as success; sandbox and approval tests pass. |
| 63–75% | **Striaworks Agency Studio.** Brand/client workspaces, lead intake/CRM, services/templates, projects/tasks/deliverables, content calendar/drafts/review, research/competitors, estimates/billing records, KPI reporting, audit history and brand isolation. Marketing, mail, publish and billing actions remain review/permission gated. | A demo agency can take a client from intake to delivery/reporting with persistent data and isolated brands; external actions require explicit configuration and approval. |
| 75–85% | **OCR/DocAI and document workflows.** Connect the separate OCR product via a documented contract; upload/classify, extract fields with page references and confidence, correct/review low-confidence values, search document memory, generate exact summaries/drafts, retain/delete/export safely. Keep OCR commercially deployable as its own service. | Representative documents produce reviewable, traceable fields; no third-party processing unless Dhruv configures and approves it. |
| 85–92% | **Connected projects.** Inventory and integrate the two trading portals, OCR and e-commerce project. Start with health/read-only contracts, then permission control and research jobs, then paper trading/reconciliation and e-commerce workflows. Add project links and automated coverage checks. | Every project capability is integrated or excluded with a reason; unavailable integrations are identified; writes are permission-gated; trading remains paper-first. |
| 92–97% | **Voice, devices, Lenovo/home server and automation.** iPhone voice, Android client, watch POC, shared conversations, device check-ins, local model/search services, backups and safe node/browser/desktop act-verify loop. | Actual devices pass checklists; Lenovo has a recovery-tested setup; device data and automation states are visible and accurate. |
| 97–100% | **Full product verification and release.** Cross-page regression, security/dependency checks, performance/cost visibility, privacy/export/delete, accessibility, staging/EC2 smoke, owner acceptance and updated operations docs. | No unresolved critical issue; green supported-runtime gates; owner-tested acceptance recorded; deployed SHA and recovery plan documented. |

## Cursor batches: detailed sprint and test plan

Run the following as four Cursor batches. Each sprint can contain multiple small PRs; merge each reviewed, green PR before starting work that depends on it. Cursor may prepare independent work in separate branches/worktrees, but must not run overlapping migrations or overwrite the shared user changes. These are sprints within this one plan file; do not create a Markdown file per sprint.

### Batch A — Correct base, reliable app, usable interface (S0–S3)

| Sprint | Estimate | Work / PR slices | Required test evidence before PR |
|---|---:|---|---|
| **S0 — Baseline and missing-spec recovery** | 8–12 days | Fetch and verify the supplied `origin/main`; audit branch/PR ancestry; preserve dirty/untracked files; reconcile the four trackers and existing plans; verify app/DB/deploy state. Sprint 45 is absent: do not wait for it or invent its contents. Derive acceptance from this plan and current code. | `git status` before/after proves no user-file loss; ancestry check proves #39–#41 already in main; inventory references every changed file and open PR; run existing baseline CI/tests on Python 3.12; verify SQLite/Postgres setup and note blockers; no product change marked complete without evidence. |
| **S1 — Security, auth and operations** | 18–25 days | Break into PRs for auth/session correctness, shared network guard and permission checks, health/version/readiness, CI/DB gates, deployment/rollback/backup evidence. | Tests: valid/expired/forged/missing tokens; 401 clears client state exactly once; owner/scope isolation; SSRF blocks loopback/private/link-local/metadata and redirect-to-private; secret redaction; migration from prior schema; SQLite and Postgres 16; deploy workflow refuses non-main/unmerged revisions; rollback and restore drill in isolated environment. |
| **S2 — Persistent chats and groups** | 20–30 days | Server-backed chat list/new chat/rename/group/reassign/load history; conversation ownership and continuity; clear separation between chat history and imported memory. | API tests: CRUD, pagination/order, empty title validation, unauthorized IDs, concurrent updates, old-schema migration, channel/session isolation. UI tests: create 3 chats, switch, rename, group, reload, re-login, second browser; assert transcript persists and context does not leak between chats. Run SQLite and Postgres 16. |
| **S3 — All pages and primary controls** | 18–28 days | Map all current navigation pages to endpoints and user actions; fix endless loading, empty states, stale data, errors/retry, accessibility, responsive layouts. | Playwright matrix for every page at 375×812 and 1440×900; exercise every primary button/form/tab/select; inject 401/403/404/500/timeout/empty responses; each ends in correct data, clear error, retry, or explained unavailable state; keyboard/focus checks; no console/network errors except expected fixtures. |

### Batch B — Memory, local-first brain and quality gates (S4–S6)

| Sprint | Estimate | Work / PR slices | Required test evidence before PR |
|---|---:|---|---|
| **S4 — Personal-data import and memory** | 25–35 days | Folder/archive import, parsing, preview, dedupe, quarantine explanation, progress, raw records/provenance, reversible import batches, scoped retrieval, export/delete/retention; multilingual knowledge packs. | Security fixtures: path traversal, absolute paths, symlink/archive bombs, unsupported/large files, malformed encodings, secret-shaped strings. Functional tests: duplicate content, count reconciliation, skip/quarantine reason and raw value, interrupted/resumed import, idempotent undo, delete confirmation, scope isolation, citation points to stored source. SQLite and Postgres 16. No provider upload or external network. |
| **S5 — Brain routing and self-hosted web search** | 25–35 days | Local answer path for ordinary conversation, basic language/programming/math and approved project memory; context builder and evidence; self-hosted SearXNG broker and guarded fetch; unavailable states; only one optional escalation for complex requests. | Route table tests show greeting/basic SEO/“what is Dhruv-AI?”/simple math/project-memory questions make zero provider calls and create zero missions. Search tests use local fixture broker; exact-URL fetch uses fixture site; source attribution matches fetched content; broker missing/timeouts return honest status; adversarial private URL, redirects and secret-shaped prompts refuse safely. |
| **S6 — Domain evaluation and model selection** | 15–22 days | Holdout question sets for conversation, English/Hindi/Gujarati/Marathi/Hinglish, math, code, SEO, memory, research, agency and trading; compare local route with selected providers; decide whether fine-tuning/LoRA has evidence. | Reproducible offline evaluation with fixed seeds/version metadata; holdout cannot enter training/import; exact arithmetic cases; multilingual rubrics reviewed by Dhruv; citation precision and unsupported-claim counts; failure examples retained; scorecard reports latency/cost/quality; no claim of parity/frontier level without threshold results on two runs. |

### Batch C — Tasks, Agency and document workflows (S7–S9)

| Sprint | Estimate | Work / PR slices | Required test evidence before PR |
|---|---:|---|---|
| **S7 — Missions, planning, research and project workshop** | 25–35 days | Typed plan validation; task/missions truthful state machine; approval/budget/retry/idempotency; research jobs; browser and code workspace; isolated Python and reviewable patch/test flow. | State transition tests prove a task cannot be `completed` without successful outputs; failed tool/model/worker cannot masquerade as success; idempotent retry does not duplicate side effects; approval tests cover approve/reject/expiry/replay; sandbox cannot read secrets or reach metadata/private network; repository patch is diff-only and never pushes; UI follows queued/running/failed/cancelled/completed states. |
| **S8 — Striaworks Agency Studio** | 24–34 days | Brand/client CRM, intake/leads, service catalog/templates, project plans/tasks/deliverables, content pipeline/calendar/review, competitors/research, estimates and billing records, KPI dashboards and audit history. | API and browser workflow: create two brands, onboard client, qualify lead, create project, assign tasks, draft/review content, produce estimate and KPI; reload persistence; cross-brand read/write must be denied; decimal totals and status transitions; append-only audit evidence; mail/publish/billing connectors show disconnected until configured and cannot send/charge in tests. |
| **S9 — OCR/DocAI and document-to-action** | 18–26 days | Private upload, OCR adapter contract, classify/extract fields, confidence/page positions, corrections, searchable document memory, summaries/drafts, retention/delete/export. Keep commercial OCR product boundaries intact. | Contract tests with fake DocAI and representative fixtures; page number/field confidence survives round-trip; low confidence requires review; malformed/oversized uploads rejected; tenant isolation, malware/type checks, private storage, retention and deletion; extracted totals reconcile with hand-checked values; generated draft uses only extracted/reviewed fields. |

### Batch D — Project integrations, devices and complete release (S10–S12)

| Sprint | Estimate | Work / PR slices | Required test evidence before PR |
|---|---:|---|---|
| **S10 — E-commerce, Crypto/NSE and connected-project contracts** | 40–55 days | Inventory every route/job/setting in e-commerce, both trading portals and OCR; health/read-only data first; permission center; research/combined reports; paper proposals/execution/reconciliation; advisories; e-commerce catalog/order workflows. | Contract fixtures for every disposition; fail CI on an unclassified route/job/setting; disconnected/stale engine tests show unavailable, not fabricated balances/prices; auth/permission boundary and audit tests per action; paper proposal follows through engine response and reconciliation; no live order/key-management in default tests; e-commerce write actions use approval and idempotency; all four project repos report tested commit. |
| **S11 — Voice, mobile, watch, Lenovo and node automation** | 25–35 days | iPhone/Android voice clients, watch POC disposition, shared conversation identity, device check-ins, Lenovo local model/search services, backup and safe browser/desktop act-verify loop. | Device/API tests: signed enrollment, replay rejection, stale device, offline queue/reconnect, timestamp/time-zone correctness, data deletion; voice test confirms raw audio retention follows declared policy; node tests deny unapproved tools, private network and secret reads; screenshot/action flow verifies result after each action; actual-device checklist and Lenovo restore drill signed with device/build SHA. |
| **S12 — Product-wide acceptance and release** | 18–25 days | Close high-severity gaps, full regression, load/accessibility/security/privacy review, staged deploy, production-like EC2 check, rollback and operational handoff. | Run `make check`; full SQLite and Postgres 16 suites; UI suite for every route/control; offline skill smoke; dependency and secret scans; migration upgrade/rollback; backup restore; performance and request budget; signed Dhruv manual acceptance checklist; deploy only merged `main`; compare served SHA to merged SHA and run post-deploy smoke. |

**Planned total:** 279–392 engineering days. S0’s tracker reconciliation does not reduce that range until this PR is merged. After it merges, remaining product work is S1–S12, about **271–380 days**, because the 8–12 day S0 slice is the reconciliation recorded here and not a finished product checkpoint. Postgres 16 and the EC2 SHA are still open inside S0’s exit criteria, so the 0–5% checkpoint is not counted yet.

### Suggested Cursor launch batches

1. **Batch A first:** S0 is this baseline PR. After it merges, S1 starts. After S1 merges, S2 and S3 can be separate PRs. Do not combine auth, chat schema, and UI redesign into one large PR.
2. **Batch B next:** after the auth/data contracts are stable, S4 and S5 may be developed on separate lanes; S6 uses their merged interfaces and fixture corpus.
3. **Batch C:** S7, S8 and S9 can progress in separate worktrees only after shared identity, authorization, upload and audit contracts are agreed. Each PR names its APIs and migrations.
4. **Batch D:** begin read-only integrations first. Device/home-node work can proceed separately after enrollment contracts; S12 waits for all feature PRs and owner testing.
5. For every batch, Cursor raises small PRs into `main`; Dhruv reviews/merges each green PR, and Cursor rebases the next dependent work on the new main SHA.

### Common sprint PR checklist

- Link each PR to a sprint/ticket, acceptance criteria, migration and rollback note.
- Add failing regression tests first for bugs, then implementation and positive/negative tests.
- Run focused tests, `make check`, SQLite suite, Postgres 16 suite, UI suite for affected screens, and `git diff --check`; list exact commands and counts.
- Test unauthorized, malformed, unavailable, empty, timeout, duplicate, retry and recovery cases relevant to the change.
- Update this plan’s status links and one of the three execution trackers; do not create a new status/sprint markdown.
- State clearly whether PR is opened, approved, merged, deployed, or manually accepted. These are distinct states.

## PR and merge cadence

1. Start from the latest `origin/main` for each feature branch; do not work from the stale local `main`.
2. Keep each PR to one reviewable vertical slice (API + UI + tests + docs/migration as needed).
3. Merge a PR into `main` as soon as its review and CI pass; then rebase dependent work on the new `main`. Do not wait to bundle unrelated completed features into a mega-PR.
4. Parallel development is useful only for non-overlapping work with agreed API/schema contracts. Keep migrations and shared chat/UI files in one active lane at a time.
5. No secrets in prompts/commits; no production data in tests. Tests use Python 3.12, SQLite and Postgres 16, deterministic fixtures and no public network/provider spend.
6. EC2 deployment is allowed only through the approved main-branch pipeline after merge. Record the exact deployed SHA and run a smoke test; a merged PR alone is not proof of deployment.
7. Every feature moves through the four files: planned → completed pending merge → merged. Dhruv’s manual acceptance is a separate sign-off in the Tested by Dhruv file.

## Timeline

The existing sprint index estimates **275–390 focused engineering days** across Dhruv-AI and connected projects. This baseline does not reduce that range: merged history is recorded, and no later checkpoint has owner acceptance or a Postgres run.

| Capacity | Estimate | Conditions |
|---|---:|---|
| One Cursor lane, mostly sequential | **14–24 months** | 4–5 focused workdays/week; timely reviews and owner setup. |
| Two or three isolated Cursor lanes, PRs reviewed/merged frequently | **8–14 months** | Work is genuinely independent, integration ownership is clear, review/CI takes 1–2 days, and external repos/devices are available. |
| Useful MVP: baseline through brain/search plus reliable chat/UI | **8–12 weeks** | Does not include full Agency automation, connected trading controls, mobile voice, or broad desktop automation. |

The full product estimate is a planning range, not a promise. Parallel coding does not remove integration, device tests, business decisions, review, or deployment time. Likely owner dependencies: Lenovo/Tailscale access; Android/iPhone/watch test time; consented sample documents and memory-import review; access/maintainers for e-commerce, Crypto, NSE and OCR repositories; mail/calendar choices; weekly PR review; a local Postgres 16 install. Live trading and unattended external agency actions are separate later go/no-go decisions.
