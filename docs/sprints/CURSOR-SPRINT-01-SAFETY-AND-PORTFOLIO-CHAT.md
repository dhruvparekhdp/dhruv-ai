# Cursor Sprint 01 — Safety baseline and portfolio chat

> **Absorbed into Sprint 08 (SKL-001 to SKL-003) per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026. Do not implement from this file.**

**Status:** Ready for Cursor planning/implementation  
**Snapshot:** 28 Nov 2026  
**Estimated effort:** 6–10 engineering days, plus any changes required in the separate Crypto/NSE services  
**Goal:** Close the most urgent public-exposure risks, then make the existing read-only Crypto/NSE data usable from Jarvis chat without inventing balances or mixing books.

## Sprint outcome

Jarvis has a narrow, auditable read-only path for a user asking about paper trading balances and profit/loss, and unsafe node dispatch/shell paths are closed or explicitly disabled. If an upstream service does not provide account equity/balance, Jarvis says so and still reports only values it can calculate from available data.

Do this on a dedicated Cursor branch/worktree. Preserve all existing user edits and untracked files in the current checkout. Do not deploy, publish, merge, or add live order execution.

## Workstream A — public execution safety (priority 0)

1. Re-read the current node command path, dispatch route, permission policy, and task approval lifecycle. Confirm each finding against current code before changing it.
2. Remove `shell=True` from node execution. Prefer a typed executable plus argument array and strict per-tool schemas. Reject shell operators, substitutions, redirects, pipelines, and unknown executables. If compatibility prevents this in one change, disable the vulnerable command path until migrated.
3. Ensure every node action goes through the same permission/risk policy, including direct `/api/v1/nodes/dispatch`. Prefer typed routes over a generic command field.
4. Add tests proving shell metacharacters cannot run a second command and direct dispatch cannot bypass permission checks. Keep the existing approval policy intact.
5. Inspect `web.fetch` for SSRF. Reject loopback, private, link-local, multicast, and cloud metadata targets after DNS resolution and on every redirect. If comprehensive defense does not fit this sprint, disable access to private and metadata ranges and document the limitation.
6. Repair restart recovery for approved/running missions: make transitions idempotent, restart recoverable work, and ensure an approval resolved after restart wakes the correct runner. Do not duplicate side effects.

## Workstream B — portfolio read path from chat (priority 1)

1. Trace `/api/v1/command`, intent classification, the portfolio analyst, trading tools, and the Crypto/NSE adapter contracts. Reuse the typed read-only service and tool definitions.
2. Add a narrow portfolio request route through the existing analyst/tool path. Do not give general chat arbitrary tool access. Keep free-form personal chat behavior unchanged.
3. Use only GET/read tools. No order creation, modification, cancellation, exchange credentials, or live trading in this sprint.
4. Request/contract the upstream fields needed for a truthful report:
   - account cash and marked account equity/balance, explicitly defined;
   - open positions and unrealized P&L;
   - realized P&L for a stated period;
   - book mode (paper or shadow), currency, as-of time, and completeness/pagination status.
5. Until those fields exist, never infer balance from P&L. Return `balance unavailable from source` and separately report available P&L/positions.
6. Keep Crypto and NSE results in separate sections. Never add INR and USDT. Never combine paper and shadow. Do not label partial or stale results as complete.
7. Surface provider/adapter errors, stale data, empty data, and truncated history in both the answer and structured logs. Do not silently fall back to a confident model-generated answer.
8. Update the old Phase 1 prompt/router copy so it reflects actual capabilities and clearly states the available portfolio tools and limits.

## Day-by-day plan

| Day | Cursor focus | Review artifact |
|---|---|---|
| 1 | Map request path, current permission gates, node execution, and data contracts. Write a short implementation plan and confirm each reported risk. | Path map and confirmed finding list |
| 2–3 | Fix shell execution and direct-dispatch policy; add focused security tests. Add SSRF guard or disable private-range fetching. | Diff plus tests for bypass attempts |
| 4 | Fix mission/approval recovery with idempotent startup behavior and restart coverage. | Recovery state table and tests |
| 5 | Implement typed portfolio intent and read-only tool orchestration from chat. Correct stale prompts and preserve ordinary chat. | Request/response examples and tests |
| 6–7 | Integrate explicit source fields where available; implement missing/stale/partial states and currency/mode separation. Coordinate upstream contract changes if required. | Adapter fixtures and partial-data examples |
| 8–10 | Regression review, docs, manual acceptance against test adapters, and report any upstream dependency that blocks real account balance. | Reviewable PR and acceptance report |

These are engineering-day estimates, not calendar promises. If Crypto/NSE services need changes, deliver the Jarvis-side “balance unavailable” behavior without fabricating values and track the source work separately.

## Acceptance criteria

### Security and recovery

- A command such as `printf safe; touch /tmp/should-not-exist` cannot execute its second part through any node API.
- Direct node dispatch is rejected unless its typed action is permitted and any required approval is satisfied.
- `web.fetch` cannot read loopback, RFC1918/private, link-local, or metadata endpoints, including through redirects or DNS rebinding attempts covered by the design.
- A service restart does not lose an approved mission or cause the same side effect to execute twice.
- Logs identify task, tool, policy decision, and result without recording secrets.

### Portfolio chat

- Asking “get me all paper cycle balance with profit and loss from the Crypto and NSE projects” routes to read-only portfolio logic rather than the stale Phase 1 refusal.
- With complete source fields, the response shows separate Crypto and NSE sections, mode, currency, as-of time, balance/equity semantics, realized and unrealized P&L, and freshness.
- If only the current contract is available, the response explicitly says account balance/equity is not provided and reports only supported P&L/position data.
- INR and USDT are never summed; paper and shadow are never merged.
- A missing, stale, failed, or truncated feed is called out, and successful data from the other feed can still be shown as partial.
- General chat cannot invoke arbitrary tools, and no write/order action is reachable from the portfolio request.
- Existing chat, auth, provider-key settings, and iOS API contracts continue to work.

## Required verification

Cursor should run focused unit/integration tests for every changed path, then the repository's relevant full checks. Include the exact commands and exit codes in the PR. Add manual checks using fixtures or a non-production adapter. Do not expose the user's live API keys or rely on live order endpoints for verification.

## Not part of this sprint

- iPhone voice mode, wake-word detection, background listening, or PSTN phone calls.
- Android, GUI automation, JarvisOS, episodic/procedural memory.
- Broker or exchange order execution.
- Production deployment, public DNS cutover, merge, or release.

## Cursor kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-01-SAFETY-AND-PORTFOLIO-CHAT.md`. First inspect the current code and report which listed findings still reproduce. Work only in a dedicated branch/worktree and preserve the dirty source checkout and its untracked files. Close the node shell/dispatch safety gaps and mission recovery first. Then add a narrowly scoped, read-only portfolio chat path that reuses the existing Crypto/NSE typed tools. Never infer balances, combine INR with USDT, or combine paper with shadow. If an upstream service lacks account equity, show it as unavailable and report supported P&L separately. Add tests for security bypasses, recovery, complete and partial portfolio results, and ordinary chat. Do not deploy, merge, or add order execution. Finish with a diff summary, exact verification commands/results, source API dependencies, and known limitations.

