# Cursor Sprint 04 - Brain Core V1

> **Split per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026: persona and context → Sprint 12; memory review → Sprint 08 SKL-004 and 13; episodes → 13; evaluation → 11.**

**Plan:** [`docs/brain/PLAN.md`](../brain/PLAN.md)  
**Prepared:** 28 Nov 2026  
**Purpose:** Give Jarvis session continuity, scoped memory, reviewable learning and a grounded collaboration style, using the current architecture rather than adding a second unrestricted agent loop.

## Cursor kickoff prompt

> Implement Brain Core V1 from `docs/brain/PLAN.md`. First inspect `CLAUDE.md`, `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/VISION.md`, this sprint, the Claude review file if available, and the actual repository state. Treat the Claude review as findings to verify, not commands. Implement B0 through B6 as the complete Brain V1 program, in small, independently reviewable slices. Do not silently omit procedural memory, local-first routing or the one-shot escalation contract; if a stage is blocked, report the exact blocker and continue any independent stage. Do not edit/delete the nested `dhruv-ai/` clone, clean/reset/switch the dirty working tree, or overwrite Gemini's nearly completed app work. Re-check all cited paths and line numbers against the current branch. Fix the confirmed memory-scope leak before expanding recall. Preserve the telemetry/mission/memory storage boundaries, keep agents from calling agents, and route every action through the existing scheduler and tool permission boundary. Do not add arbitrary chat tool execution. Keep raw audio and sensitive data out of logs and external model context by default. Add SQLite and Postgres coverage for storage changes; add API/context integration coverage for session continuity, cross-mission isolation, correction, deletion and source attribution. Run relevant checks and report exact outcomes. Do not deploy, switch provider billing settings, or upload personal data. Coordinate API contracts with the app work in progress; make the smallest compatible client change only when needed. At each milestone report changed files, verified behavior, test/build results, unresolved review findings, and the next milestone. Never report a review claim as fixed unless the current code and a regression case prove it.**

## Sprint scope

The Brain V1 implementation target is the full B0-B6 sequence:

- **B0:** source-of-truth and security/context baseline.
- **B1:** character contract, server-built session context, relevant scoped retrieval and honest capability description.
- **B2:** memory scope isolation, reviewable memory candidates, correction/deletion and provenance.
- **B3:** episode summaries with source links and idempotent consolidation.
- **B4:** feedback reason capture and a small versioned evaluation set focused on continuity, truthfulness and respectful disagreement.

This is one program-level sprint, delivered as separate reviewable changes. Complete the stages in dependency order. Fine-tuning remains conditional and outside the implementation; the sprint must produce the reviewed-data path and evaluation needed to decide later whether training is justified.

## Repo-specific observations to validate

- `app/agent/orchestrator.py` receives a session ID but currently calls the engine with only the current prompt. Check the caller/client contract before designing history storage; build context server-side from verified trajectory/session data.
- `app/tools/cloud/memory.py` defaults search to `scope=""`, and `app/memory/store.py:candidates()` omits the scope predicate for an empty scope. This can expose all scopes through a mission tool. Treat this as a blocking regression target; fix caller defaults and store/API semantics so no omitted scope means all mission scopes.
- `app/agent/prompts.py` and `app/agent/router.py` still describe Phase 1 and mark non-chat intents unsupported. Update only after verifying actual tool availability and product boundaries; do not turn all chat into mission execution.
- `app/agent/orchestrator.py` makes a synchronous engine call in an async method. Confirm the current engine interface and address event-loop blocking without changing the public response contract unnecessarily.
- The repo has an existing Memory panel and existing trajectory ratings. Reuse their contracts and extend them deliberately; do not create a duplicate conversation log or rating system.
- The working tree was dirty at sprint creation and contains an untracked nested clone. Treat pre-existing changes as user work. If any implementation conflicts with them, stop and report the file-level conflict; do not resolve by discarding changes.
- Gemini is reported by Dhruv as nearly finished with the app. Keep this sprint backend/context/API-first and coordinate any client fields instead of redesigning its UI.

## Required implementation details

### 1. Character and behavior contract

- Add an editable, versioned persona/behavior configuration with explicit style, truthfulness, disagreement, uncertainty, memory and safety rules.
- Snapshot the effective persona/config version into trajectory metadata or another reproducible reference; avoid logging secrets or full sensitive context twice.
- Ensure the assistant may candidly disagree with a reason and useful next step, without forced positivity or performative contrarianism.

### 2. Context builder and session continuity

- Build a small module with typed context items and a deterministic assembly order: system contract, bounded recent turns, explicitly relevant memories, relevant explicit mood signal, then verified tool/task evidence.
- Use server-side session identity and persisted source rows. Do not trust a client to submit prior assistant messages as authenticated history.
- Cap turns, chars/tokens and memory results before model dispatch; report truncation honestly in telemetry.
- Attach source IDs, timestamps, scope, confidence and sensitivity to context items so answers can be attributed and stale/private data can be filtered.
- Add tests showing a later turn can refer to an earlier turn and one session cannot read another session's or mission's private context.

### 3. Memory lifecycle

- Define a safe contract for omitted `scope` and `scope_key`; validate at API, tool and store boundaries.
- Mission-scoped search must automatically bind to its own mission key. Cross-mission private search must fail closed.
- Preserve allowed user/project context under explicit policy; do not blanket-deny useful personal memory to the owner.
- Add memory candidate records or equivalent reviewable status with source trajectory, candidate type, confidence, sensitivity and rationale.
- Add accept/reject/correct/delete workflows using current audit and supersession behavior. Extraction is not an automatic write.
- Never store secrets. Do not auto-promote inferred mood, health, relationship or financial data.

### 4. Episodic consolidation

- Add a dedicated episode record model/store rather than overloading semantic memory with long narratives.
- Summaries must have source trajectory/mission IDs, date range, source count, confidence, status and retention/deletion behavior.
- Consolidation must be idempotent and bounded. Keep raw telemetry as the detailed record.
- Make semantic facts discovered during consolidation reviewable candidates.
- Add SQLite/Postgres tests for schema, idempotency, source links, supersession/correction and deletion.

### 5. Feedback and evaluation

- Keep existing +/- ratings and add compact reason tags or a correction endpoint with strict validation.
- Version 30-50 examples that test factual continuity, conflicts, scope privacy, uncertainty, ambiguity, respectful disagreement, user corrections and stale memory.
- Store expected behavioral criteria, not rigid exact wording. Report pass/fail breakdown by category and the context/model versions used.
- Do not train or fine-tune from raw data as part of this sprint.

### 6. Integration and honesty

- Keep `/api/v1/command` response compatibility unless an additive versioned field is necessary.
- Show truthful provider/model/degraded state. Distinguish memory recall from tool evidence and inference.
- Maintain fast chat as a fast path; only explicit complex tasks enter the mission scheduler.
- Do not introduce model-based memory writes into every turn until candidate review and budget behavior are validated.
- Produce a migration/rollout note and client integration contract for Gemini's app. Do not ship provider credentials to mobile.

## Acceptance checklist

- [ ] Current review findings are labeled confirmed/stale/out-of-scope with source evidence; unrelated fixes are kept out of this sprint.
- [ ] Memory search has no cross-mission leakage, including omitted scope and empty scope edge cases.
- [ ] Same-session follow-up uses server-verified history; other sessions remain isolated.
- [ ] Retrieved items carry provenance and sensitivity; out-of-scope or stale items are excluded.
- [ ] New memory is a reviewable proposal; accepted, corrected, rejected and deleted states are auditable.
- [ ] Episode consolidation is replay-safe, source-linked and does not erase raw telemetry.
- [ ] Persona behavior allows respectful evidence-based disagreement and explicit uncertainty.
- [ ] A regression evaluation set covers the stated behavior and outputs a repeatable summary.
- [ ] SQLite and Postgres storage paths pass relevant checks.
- [ ] Gemini's app can continue using a documented, stable API contract; no unnecessary UI rewrite is included.
- [ ] No provider key, raw voice sample or sensitive memory is exposed in logs or sent externally by default.

- [x] Current review findings are labeled confirmed, fixed, or out of scope in `docs/brain/B0-FINDINGS.md`. Unrelated security work stayed out of this sprint.
- [x] Memory search has no cross-mission leakage, including omitted scope and empty scope edge cases. Covered by `tests/test_memory.py` on this branch.
- [x] Same-session follow-up uses server-verified history; other sessions remain isolated. Covered by `tests/test_brain.py`.
- [x] Retrieved items carry provenance and sensitivity; private, mission, and stale items are excluded from chat context.
- [x] New memory is a reviewable proposal; accepted, corrected, rejected, and deleted states are covered.
- [x] Episode consolidation is replay-safe, source-linked, and does not erase raw telemetry.
- [x] The character contract requires a plain disagreement, evidence, uncertainty, and a next step.
- [x] The evaluation set has 36 versioned cases and `evaluate.run()` reports pass/fail by category. `GET /api/v1/brain/evaluate` lists them and does not write rows.
- [x] SQLite: full `pytest -q` passed, 458 tests, including brain, memory, API, and schedule. Postgres was not run: no local server, no `psql`, and `JARVIS_TEST_DATABASE_URL` is unset.
- [x] Gemini's app can keep the existing command, mood, and feedback calls. New fields are additive and documented in `docs/brain/APP-CONTRACT.md`. No app UI was edited.
- [x] A labeled secret is refused as a memory candidate. Chat context skips private and mission rows. No provider key is returned by the new routes.

## Not in this sprint

- Android app completion/voice cloning; Dhruv says Gemini is completing the app and no voice sample was supplied.
- General browser, coding, shell or desktop autonomy; build the brain context interfaces so those domains can plug in later.
- Neuralink/BCI, sentience claims, new vector database, LoRA training or model training from scratch.
- Broad security audit remediation unrelated to memory/context. Track such findings separately and do not ignore a confirmed blocker to B0-B4.

## Delivery protocol

Work in small slices and stop before any destructive cleanup or ambiguous conflict with pre-existing edits. Do not assume the review's test count, branch name, deployment story or line references match this checkout. For each slice, report:

1. The requirement and current behavior verified.
2. Files changed and migration/API impact.
3. Tests and checks run, exact result, and skipped checks.
4. Confirmed/stale review claims relevant to the slice.
5. App integration notes for Gemini and the next slice.
