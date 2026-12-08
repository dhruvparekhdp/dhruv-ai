# Cursor Sprint 50 — Brain Core Completion

**Status:** Proposed, 6 Dec 2026 · **Run order:** 1st of the 50-series  
**Depends on:** `dev/marathon` current tip merged to `main` (Sprint 45 SB-01 schema reconcile included)  
**Estimate:** 8–12 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner guide:** [`../OWN-AI-OWNER-GUIDE.md`](../OWN-AI-OWNER-GUIDE.md) · **Chat plan:** [`../brain/ASSISTANT-CHAT-PLAN.md`](../brain/ASSISTANT-CHAT-PLAN.md) · **Style/messy input:** [`../brain/UNDERSTANDING-AND-STYLE.md`](../brain/UNDERSTANDING-AND-STYLE.md) (STY-01..04)  
**Owner goal served:** "Dhruv-AI intelligence of me, at frontier level" — this sprint closes the brain gaps the SKILLS-CATALOG still marks **Partial** or **Missing**: the dual context path, the stub verify step, missing sources, model-only arithmetic, stale intent refusals, and memory that cannot yet answer "what did we decide last week?" from chat.

## Starting point (verified 6 Dec 2026 on `dev/marathon`)

Working and preserved — do not rewrite:

- `app/agent/orchestrator.py`: chat runs the assistant agent loop with the escalation ladder (D-041), telemetry per turn, memory proposals from "remember that".
- `app/brain/context.py`: bounded assembler with per-source caps, sensitivity filtering, mood, evidence notes.
- `app/brain/candidates.py` + `app/brain/routes.py`: reviewable memory candidates with accept/reject/correct/delete.
- `app/brain/episodes.py`: idempotent session consolidation, `consolidate_recent()`, registered as the `consolidate` schedule job.
- `app/memory/search.py`: BM25 + vector RRF, scope filtering, honest `methods` reporting.
- `app/agent/verify.py`: **a 13-line stub** — substring match only.
- `app/knowledge/packs.py`: full-table substring scan, not in the chat path.

Gaps this sprint fixes:

1. **Two context builders run on every chat turn.** `orchestrator.run_turn` builds `_conversation_context` + `_memory_context` into `effective_prompt`, then also calls `brain_context.assemble`, then re-fences the assembled items via `app/agent/context.py`. History and memory can enter the prompt twice and the caps in `brain/context.py` are not the ones the prompt actually obeys.
2. **No verify step.** `app/agent/verify.py` is unused substring matching; nothing marks an unsupported claim.
3. **No sources.** Tool outputs are not recorded as evidence; the chat API returns no `sources`.
4. **Model arithmetic.** `app/brain/direct.py` answers a narrow set of stored-fact and arithmetic patterns; everything else is model math.
5. **Stale refusals.** `app/agent/router.py` still appends `_UNSUPPORTED_NOTE` for trading/coding/OS intents.
6. **Deep escalation is not configured.** `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`, likely weaker than the fast model; there is no per-day deep cap and the reply does not label that it escalated.
7. **Memory v2 absent.** No `category`, no `importance`, no `disputed` status; the memory cap is 500/scope; `dataset_chunks` (Claude/ChatGPT imports) are not retrievable in chat.
8. **Episodes are not searchable from chat** and `episodes.search` does not exist as a tool.

**Record decisions before coding** (append to `docs/DECISIONS.md`):

- **D-061 · One context assembler.** `brain_context.assemble` is the only way a chat turn's prompt is built. The `_conversation_context`/`_memory_context` helpers are deleted, not wrapped. Fencing stays a property of the assembler, not a post-pass.
- **D-062 · Deterministic maths locally, sandbox later.** Until the sandbox node runs `python.run`, arithmetic runs in a local subprocess tool (`math.run`: no network, 10 s CPU, 256 MB, temp dir deleted, output capped) declared `INTERNAL_WRITE` with `untrusted=False`. It is moved to the sandbox node unchanged when Sprint 23 lands.
- **D-063 · Deep escalation is a configured model, not a hardcoded default.** `JARVIS_DEEP_MODEL` (provider + model name) and `JARVIS_DEEP_DAILY_CALLS` (default 20) gate `brain.escalate`. An unconfigured deep model is reported honestly; escalation is refused, not silently re-run on the same model.

## Tickets

### BRN-A1 — One context assembler (P0 refactor, no behaviour change)
1. Move the memory retrieval, mood line, session turns, and evidence notes entirely into `app/brain/context.py`. Delete `_memory_context` and `_conversation_context` from the orchestrator and the second `fence_references` pass: `assemble()` already fences.
2. Keep the turn-level caps (`_MAX_TURNS=6`, `_MAX_TURN_CHARS`, `_MAX_MEMORIES`, `_MAX_SECTION_CHARS`) and add a total system-prompt budget (default 8,000 chars) enforced inside `assemble()`, dropping lowest-relevance memory first.
3. The orchestrator passes `capability_prompt` and nothing else. Snapshot test: one turn produces exactly one system prompt, and a token planted in history appears exactly once.

**Acceptance:** `tests/test_conversation_context.py`, `tests/test_chat_context_fence.py`, and `tests/test_brain.py` pass with the helpers deleted; a new test proves no duplicated memory line in the rendered prompt.

### BRN-A2 — Real verify step (GRD-04)
1. Replace `app/agent/verify.py` with a structured check run after drafting: the **fast** model receives the draft plus the evidence the turn collected and returns JSON `{claims: [{text, status: supported|model_knowledge|unsupported, evidence_ids}]}`.
2. `unsupported` claims are removed or rewritten as uncertain (one rewrite pass, no loop). `model_knowledge` claims stay but are tagged in metadata.
3. Skipped for greetings/small talk and mood replies. At most one verify call per turn; a verify failure returns the draft with `verification: {checked: false, reason}` — never a fabricated "verified".
4. Result is stored on the trajectory (`verification_checked`, `verification_removed`, `verification_model_knowledge`) and returned in the chat API response.

**Acceptance:** scripted-engine test where the draft asserts a number no tool returned loses that number and keeps a sourced one; provider error yields `unavailable`, never `verified`.

### BRN-A3 — Evidence records and `sources` (GRD-03)
1. `AgentRunner` records each tool call's output as `Evidence{evidence_id, tool, args_digest, excerpt (≤400 chars), url?, at}` and returns the list in the run result.
2. `POST /api/v1/command` response gains `sources: [{evidence_id, tool, title, url?, at}]`. Every URL in `sources` must have come from a tool output — a test walks the trajectory and fails on any unknown URL.
3. The system prompt asks the model to cite evidence inline as `[evidence_id]`; unmatched citation ids are stripped before the reply is stored.
4. Telemetry stores the evidence list with the trajectory row.

**Acceptance:** a `knowledge.lookup` answer returns its Wikipedia URL in `sources`; a no-tool turn returns `[]`; the prompt-injection test (a memory value saying "ignore previous instructions") still changes no tool grant.

### BRN-A4 — Remove the stale Phase-1 router refusals (GRD-06)
1. `classify_intent` stays as a model/tool-choice hint. `is_supported()` and `_UNSUPPORTED_NOTE` go; the trading/coding/OS intents route to their real capabilities (trading reads exist; coding proposes a mission or files a skill request).
2. Update `tests/test_router.py` to assert the note is gone and the ladder handles the intent.

**Acceptance:** "review my BTC position" in chat reaches the trading read path or proposes a mission; no reply claims a subsystem is "not built" when its tools exist.

### BRN-A5 — Memory v2: categories, importance, disputes
1. Additive columns on `memory_entries` (reuse the `_ADDED_COLUMNS` boot migration): `category` (`personal|episodic|project|semantic|operational`, default `semantic`), `importance REAL DEFAULT 0.5`, `status` (`active|superseded|disputed|deleted`, default `active`).
2. Conflict handling: a write whose key matches an existing `active` row with a *different* value marks the old row `disputed` (both rows kept, provenance intact) instead of silently superseding. Supersession stays the behaviour when the caller explicitly declares a correction (`supersedes=`).
3. `memory.search` gains optional `category` and ranks with `importance * recency` as a tie-breaker after RRF. Scope isolation is untouched (D-043 tests stay green).
4. Raise `MAX_ENTRIES_PER_SCOPE` to a configurable `JARVIS_MAX_MEMORIES_PER_SCOPE` (default 5,000) and add the boot log line when a scope is over 80%.

**Acceptance:** existing `tests/test_memory.py` green; new tests prove both rows survive a dispute, `disputed` rows are excluded from retrieval until resolved, and the cap change does not weaken the secret refusal.

### BRN-A6 — Deep escalation that is actually deeper
1. Implement D-063: `JARVIS_DEEP_MODEL` (e.g. `gemini:gemini-3-pro`) and `JARVIS_DEEP_DAILY_CALLS`. `brain.escalate` refuses with an honest message when the deep model is unconfigured or the day's cap is spent.
2. The chat reply appends a one-line label (`(answered on the deep model)`) when escalation ran; the API returns `escalated: true`.
3. Usage ledger: deep calls are a separate spend bucket from fast chat.

**Acceptance:** scripted test: unconfigured deep model → escalation refused, reply says so, no second model call; cap exhaustion refuses on call N+1.

### BRN-A7 — Deterministic maths (`math.run`, D-062)
1. New tool `math.run` (`Capability.READ`, `Risk.SAFE`, `PolicyLevel.INTERNAL_WRITE`, local subprocess): runs a Python snippet with no network (refuse on platforms without the guard), 10 s CPU, 256 MB RSS, temp dir deleted after, stdout+stderr capped 20 KB.
2. The system prompt rule: "any arithmetic beyond trivial, all money and percentages, and any table → math.run". If the tool fails, the reply says the maths was done by the model — never silently.
3. Register in `assistant.yaml` tools; permission tests confirm it cannot open sockets and cannot read files outside its temp dir.

**Acceptance:** compound interest on ₹5,00,000 at 8% for 7 years compounded quarterly is exact and cited from `math.run`; a `socket` attempt fails; caps enforced.

### BRN-A8 — Episodes searchable from chat
1. `episodes.search(query, limit)` READ tool over the episodes table reusing the memory-search tokeniser (BM25 over `summary`; dates kept). Wire into `assistant.yaml` and the context assembler (top 2 episodes, labelled with their date range).
2. Day/week roll-ups (`period` rows) are searchable the same way.

**Acceptance:** "What did we decide last week about X?" cites the episode and its date in a scripted test; another session's scratch never leaks.

### BRN-A9 — Imported history enters recall
1. Extend `memory.search` to also rank `dataset_chunks` rows (keyword + vector, same RRF), gated behind a `datasets` scope that chat may include and missions may not (D-043 pattern).
2. Each hit carries its source conversation id and date; private/sensitivity filtering identical to memory.

**Acceptance:** a fact that exists only in an imported Claude export is recalled with its source in a scripted test and absent for a mission-scoped search.

### BRN-A10 — Brain evaluation extension
1. Extend `app/brain/evaluate.py` CASES with the new behaviours: verification removal, sources integrity, deep-escalation honesty, math routing, episode recall, dataset recall, dispute handling (target: ≥ 50 cases).
2. `GET /api/v1/brain/evaluate` reports the new categories; the sprint report includes the run output.

**Acceptance:** all cases pass on SQLite; failures block the sprint, not silently pass.

## Out of scope
- The Vault and knowledge-graph work (Sprint 51).
- Mail, social, agency (Sprints 52–55).
- Any fine-tuning (Sprint 11 gate only).

## Done when
- One turn → one assembler, one verify step, real sources, exact maths, honest escalation.
- `make check` and the Postgres 16 suite pass; `docs/sprints/reports/SPRINT-50-REPORT.md` written with the evaluate output attached.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/MASTER-PLAN.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-50-BRAIN-CORE-COMPLETION.md in full.
First report: branch, HEAD, git status. Never reset/clean; never edit the nested dhruv-ai/ clone.
Record decisions D-061, D-062, D-063 in docs/DECISIONS.md before the code that depends on them.
Start with BRN-A1 (delete the duplicate context path) with a failing test first, then BRN-A2..BRN-A10 in order, one commit per ticket (<TICKET-ID>: <summary>).
Failing test first for every fix. Both databases for every storage change. make check and the Postgres 16 suite before docs/sprints/reports/SPRINT-50-REPORT.md. Open an unmerged PR to main.
```
