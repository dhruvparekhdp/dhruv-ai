# Cursor Sprint 27 — Speed, Streaming and Cost

**Status:** Proposed, 1 Dec 2026 · **Run order:** 9th  
**Depends on:** Sprints 12 (verify step adds latency), 08 BRN-002/008 (provider roles) merged  
**Estimate:** 5–8 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Frontier products feel fast because they stream and because they skip work that a turn does not need. Jarvis now does more per turn (tools, verification), so it needs:
- streaming replies;
- latency budgets;
- caching;
- cost visibility, before free-tier quotas or token spend surprise Dhruv.

## Starting point (verified 1 Dec 2026)

- **No streaming:** `/api/v1/command` returns the whole reply. Telemetry has `ttft_ms` but nothing fills it.
- **Escalation:** at most one deep re-run per turn (D-041).
- **Verify step:** adds one call per factual turn (Sprint 12).
- **Usage ledger:** records tokens and estimated cost (`app/core/usage.py`, `app/core/pricing.py`).
- **No latency targets.**

## Tickets

### SPD-01 — Streaming endpoint

Add `POST /api/v1/command/stream` (Server-Sent Events). Events:
- `status` (thinking / calling tool X / verifying);
- `token` (reply text deltas);
- `sources`;
- `done` (the full metadata, matching `/command`).

**Verification interplay:** the reply streams as drafted, and the verify step's corrections arrive as a final `revision` event. The UI swaps the text if claims were removed and says so. `/command` stays unchanged for old clients.

**Acceptance:**
- Event order tests.
- Revision path test.
- Disconnect cancels the turn's remaining provider calls.

### SPD-02 — Provider streaming

Stream from Groq, Gemini, OpenAI-compatible and Ollama engines where supported; fall back to whole responses otherwise. Fill `ttft_ms` in telemetry.

**Acceptance:** fixture server streaming tests per engine type.

### SPD-03 — Skip work that is not needed

1. **Small talk** ("hi", thanks, acknowledgements): no tools offered, no verify step. Detection is deterministic and conservative.
2. **Escalation** is never offered when the deep model equals the fast model (BRN-002).
3. **Tool results** within a turn are cached per tool and arguments.

**Acceptance:** "hi" makes exactly one provider call; tests for each skip.

### SPD-04 — Latency budgets

Targets on staging, measured, not assumed:

| Turn type | p50 first token | p50 complete |
|---|---|---|
| Small talk | < 1.5 s | < 2.5 s |
| One tool | < 3 s | < 6 s |
| Research mission | — | minutes; progress events every 5 s |

Add `scripts/latency_probe.py`, which runs a fixed prompt set against staging and stores percentiles [OWNER keys]. A regression of more than 30% fails the release checklist.

**Acceptance:** the probe runs and the results are recorded in the sprint report.

### SPD-05 — Cost and quota visibility

The Insights page shows:
- tokens and estimated cost per provider per day;
- escalation count;
- verify-step share;
- free-tier quota remaining where the provider reports it (rate-limit headers).

A daily cap per provider (BRN-002/008) produces an alert at 80%.

**Acceptance:** fixture usage data renders; the 80% alert test passes.

### SPD-06 — Prompt size discipline

Measure system-prompt tokens per turn (persona, context, tools). Trim tool descriptions and context caps until a small-talk turn is under 1,500 prompt tokens and a tool turn under 4,000. Report before and after.

**Acceptance:** a test asserts the prompt-token budget with the tokenizer estimate.

## Out of scope

- Model fine-tuning for speed.
- Paid provider tiers.

## Done when

- Replies stream on web, iOS and the watch.
- Small talk is fast.
- Latency and cost are measured and visible, with alerts before quotas run out.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-27-SPEED-STREAMING-AND-COST.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Streaming must never show a claim as final that the verify step later removes without a visible revision. Keep `/api/v1/command` backward compatible.
