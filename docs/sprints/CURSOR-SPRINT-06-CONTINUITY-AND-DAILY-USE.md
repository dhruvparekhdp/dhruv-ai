# Cursor Sprint 06 — Continuity and dependable daily use

> **Split per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026: memory proposals → Sprint 08 SKL-004; morning brief → Sprint 13.**

**Plan:** [`docs/brain/PLAN.md`](../brain/PLAN.md)  
**Prepared:** 30 Nov 2026  
**Status:** Ready for implementation planning  
**Estimated effort:** 8–13 engineering days, excluding unresolved production configuration or upstream API work  
**Purpose:** Turn the selected product priorities into a small, usable daily loop: Jarvis follows a conversation, proposes memory changes for review, and delivers a factual proactive briefing reliably.

## Sprint outcome

In the primary chat channel, Jarvis can answer follow-up questions using bounded, server-verified history from that session. It can propose durable facts and corrections with evidence for the owner to review. A configured morning briefing is delivered at most once per local day, reports which inputs are stale or unavailable, and does not invent data. Existing Telegram/web/API contracts remain compatible unless a documented additive change is required.

This sprint builds on the safety/portfolio and Brain Core handoffs; it does not silently redo them. Before implementation, check the actual branch and deployment state. If a prerequisite is incomplete, close or explicitly re-scope it before depending on it.

## Dependency gate — verify first

1. Check the current source and deployment against `CURSOR-SPRINT-01-SAFETY-AND-PORTFOLIO-CHAT.md`. Record shell execution, direct node dispatch, SSRF, mission recovery, and portfolio-chat findings as confirmed, fixed, stale, or blocked. Do not assume the handoff shipped just because it exists.
2. Check the current source and client contract against `CURSOR-SPRINT-04-BRAIN-CORE.md`. Record whether server-side session history and memory scope isolation already exist. Reuse shipped work and avoid duplicate storage or API surfaces.
3. Inspect schedule configuration and the live readiness state without changing production settings. Confirm the timezone, job enablement, Telegram destination, deduplication behavior, and what data sources a briefing can actually read.
4. Preserve the existing dirty checkout and untracked files. Work in a dedicated branch/worktree; do not reset, clean, or overwrite concurrent app work.

Confirmed high-risk execution gaps block any increase in autonomous capability. Continue independent conversation work only if it does not widen permissions or expose data.

## Workstream A — conversational continuity

1. Use validated server-side session identity and persisted trajectory/session records as the source of prior turns. Do not accept client-submitted assistant history as trusted context.
2. Build a bounded context window with deterministic ordering, per-turn size limits, source IDs/timestamps, and an explicit truncation signal. Keep recent conversation separate from semantic memory and mission state.
3. Keep sessions isolated. A session must not read another session's transcript or another mission's private scratch data. Preserve existing owner authentication and API response compatibility.
4. Ensure explicit corrections in the current turn take precedence over older turns and retrieved memories. Do not let stale context override verified current data.
5. Address event-loop blocking from synchronous model calls only if it remains on the request path; retain the public command contract.

## Workstream B — reviewed memory and corrections

1. Reuse the existing memory store, search, audit trail, and Memory panel/API where possible. First make omitted scope fail closed at the API, store, and mission-tool boundaries.
2. Generate bounded candidate memories from conversation turns with source trajectory references, candidate kind (fact/preference/correction), confidence, sensitivity, and a short rationale.
3. Require explicit review to accept, reject, correct, or delete a candidate. Do not silently write model-extracted facts. Never auto-promote sensitive or inferred health, relationship, financial, identity, or emotional data.
4. A direct correction should supersede the active value while retaining inspectable provenance. Deletion must remove the fact from subsequent retrieval.
5. Keep thumbs-up/down as feedback signals; do not treat a rating by itself as consent to store a fact or change safety behavior.

## Workstream C — reliable proactive briefing

1. Reuse the current schedule runner, watcher/reminder jobs, briefing components, and Telegram channel. Do not add an event bus or another scheduler.
2. Verify and document production enablement separately from code readiness. Make any configuration change through the normal reviewed deployment path; this sprint does not deploy or alter production state.
3. Make the daily briefing idempotent across retries/restarts and use the configured local timezone. Record outcome, source timestamps, and delivery status without logging sensitive content unnecessarily.
4. Start with factual, useful sections: due todos; configured health/watchers; and read-only market/portfolio summaries only when their data is fresh and the relevant prior integration is verified. Clearly label stale, partial, missing, and failed inputs.
5. Keep the briefing opt-in/configurable, respect quiet hours, avoid duplicate or nagging messages, and provide a clear way to disable it. Do not add inferred emotional nudges or anomaly claims without a validated rule, baseline, and source evidence.

## Delivery sequence

| Stage | Work | Review artifact |
|---|---|---|
| 0 — Baseline | Verify predecessor handoffs, data contracts, schedule state, and clients; list confirmed gaps | Short source-of-truth matrix and dependency decisions |
| 1 — Context | Implement bounded server-side history and isolation, reusing existing records | API/context examples, truncation behavior, regression coverage |
| 2 — Memory loop | Fail-closed scope and reviewable candidate/correction lifecycle | Candidate lifecycle examples and provenance/deletion evidence |
| 3 — Proactive loop | Harden briefing scheduling, dedupe, freshness labels, and delivery status | Retry/restart scenarios and sample brief with partial sources |
| 4 — Integration | Verify Telegram and existing web/iOS clients against stable contracts; update docs | Compatibility notes and acceptance report |

Keep each stage independently reviewable. If upstream portfolio data is unavailable, demonstrate the explicit unavailable state and track the dependency separately; do not block continuity or memory work on it.

## Acceptance criteria

- A follow-up can refer to an earlier turn in the same session without the client resending transcript history.
- Context is capped, truncation is observable, and one session cannot retrieve another session's history.
- Mission memory tools fail closed when scope is omitted; private scratch memory remains isolated.
- Extracted memories are proposals tied to source turns; accept/reject/correct/delete are auditable, and deleted facts no longer appear in search/context.
- Corrections supersede the prior active fact without erasing its provenance.
- A briefing is emitted no more than once per configured local day after retries/restarts, and delivery/failure state is inspectable.
- Briefings label as-of time and stale, partial, unavailable, or failed data; they never combine currencies/books or invent missing balances.
- Quiet hours and opt-out are respected. No autonomous write/trading action is introduced.
- Telegram and existing chat clients continue to use documented compatible API contracts; no provider key is exposed to clients.

## Not part of this sprint

- Event-bus conversion, REST/API redesign, or a new conversation service architecture.
- Automatic unreviewed memory writes, training/fine-tuning, mood inference, or personalized nagging.
- Document ingestion, broad personal calendar integration, or Agency deletion. Freeze new Agency feature work and evaluate actual use/maintenance separately before deciding its fate.
- Local-first/Ollama migration, React Native/Flutter rewrite, Telegram-only product commitment, Android, voice, PSTN calls, or desktop automation.
- Production deployment, DNS changes, provider billing changes, real trading actions, or production data migrations without a separately reviewed rollout plan.

## Implementation kickoff

> Implement `docs/sprints/CURSOR-SPRINT-06-CONTINUITY-AND-DAILY-USE.md`. Start with Stage 0: inspect the actual repository, current clients, and predecessor sprint status. Do not assume planned work shipped. Preserve all existing user edits and untracked files. Reuse telemetry/session history, memory, scheduler, briefing, and Telegram components where they meet the acceptance criteria. Fix confirmed memory-scope leaks before broadening recall. Build history server-side from validated session records; never trust client-submitted prior assistant messages. Make new memories reviewable and source-linked. Keep briefings factual, timezone-aware, idempotent, freshness-labeled, and opt-in. Do not add arbitrary chat tool access, change production state, deploy, or widen action permissions. Add focused regression coverage for every changed contract and report exact commands/results, client compatibility, confirmed/stale findings, unresolved dependencies, and operational rollout steps.

**Status:** Stage 0 recorded. Continuity reused. Briefing delivery added. Not deployed.

## Stage 0 — source of truth

| Check | State | Evidence |
|---|---|---|
| Shell execution stays approved and on a node | Confirmed | `shell.exec` is `DANGEROUS` and `requires_node`. This sprint does not grant it. |
| Nodes dial out | Confirmed | `app/nodes/gateway.py` accepts sockets the node opened. No new dispatch. |
| Watcher SSRF | Confirmed open, not widened | Watchers still GET a configured URL and follow redirects. The briefing reads stored watcher state and does not fetch. |
| Mission recovery | Unchanged | No mission-recovery code in this sprint. |
| Portfolio chat data | Blocked for the briefing | No verified fresh portfolio read is wired in. Those sections say unavailable. |
| Server-side session history | Shipped on `cursor/brain-continuity` | `context.assemble` reads telemetry for that session. The client does not submit it. |
| Memory scope isolation | Shipped on PR 30 | Omitted scope does not search every mission. |
| Reviewable memory | Shipped on `cursor/brain-continuity` | Accept, reject, correct, and delete stay explicit. |
| Briefing clock | Was unused | `briefing_due` existed and nothing called it. The schedule now does, only when `JARVIS_BRIEFING=1`. |
| Timezone and quiet hours | Confirmed | Asia/Kolkata. Quiet hours are `[start, end)`. |
| Telegram destination | Confirmed | Owner chat, and only when the bot token and chat id are both set. |
| Production settings | Not changed | No deploy and no host env edit. |

Postgres was not run. There is no local server, `psql`, or Docker in this workspace.

## What this branch adds

- The current user message is stated to override conflicting history and memory.
- One briefing per IST day, claimed before send, including after a failed send.
- Quiet hours delay the send and do not use up the day.
- Due todo titles and watcher state are included. Notes and watcher URLs are not.
- `GET /api/v1/briefing` returns delivery status, not the briefing text.

## Not done

- A live market or portfolio section. Left unavailable on purpose.
- Watcher URL allowlisting.
- Production enablement. Set `JARVIS_BRIEFING=1` only through the normal host rollout.
