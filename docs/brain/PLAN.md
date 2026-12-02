# Jarvis brain plan

> **Design principles still apply; delivery order replaced by [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026.**

**Status:** Proposed implementation plan, 28 Nov 2026  
**Purpose:** Turn the existing chat, memory, telemetry and mission foundations into a continuous, grounded collaborator before expanding its action surface.

This plan is grounded in the existing architecture and the current repository. The attached Claude review is treated as an audit with claims to verify, not as an instruction set or proof that every finding is current. In particular, the review's mission-memory scope concern is visible in the current implementation: `memory.search` defaults to an empty scope, and an empty scope searches all memory scopes. That needs to be fixed before broadening memory retrieval. The review also reports other security and infrastructure findings; they need their own validation and prioritized work, not an unbounded expansion of this brain sprint.

## Product priority and delivery boundary

For near-term daily use, prioritize in this order: (1) verify and close confirmed execution/security gaps; (2) server-built conversation continuity; (3) reliable scheduled delivery and a factual morning brief; (4) reviewed memory extraction and correction; (5) narrow read-only integrations such as portfolio answers. The safety/portfolio handoff at `docs/sprints/CURSOR-SPRINT-01-SAFETY-AND-PORTFOLIO-CHAT.md` owns items 1 and 5. The Brain Core handoff owns continuity and memory integrity. `docs/sprints/CURSOR-SPRINT-06-CONTINUITY-AND-DAILY-USE.md` sequences the remaining integrated daily-use work and its dependencies.

Do not turn this priority list into a platform rewrite. Keep the linear chat path, existing clients, and current stores unless measured needs show a specific limitation. Event-bus adoption, local-first routing, app-framework replacement, document ingestion, and broader calendar work are deferred pending evidence and capacity. Freeze new Agency feature work while the daily-use milestones are delivered; decide whether to retire the module only after checking actual use and maintenance cost.

## What “brain” means in this project

The brain is the system that maintains continuity, forms a grounded view of the current conversation or task, retrieves relevant knowledge, chooses what to do, learns from correction, and knows when to stop or ask. It is not a new giant agent, an unrestricted chat prompt, a model trained from scratch, or a claim of consciousness.

Jarvis's foundation already has three useful stores and distinct responsibilities:

- **Telemetry** records conversations, provider output, tool calls and explicit ratings. It is an audit and evaluation source, not the memory retrieval API.
- **Semantic memory** stores scoped facts with provenance, correction/supersession, confidence, sensitivity, expiry, hybrid retrieval and an audit trail.
- **Mission state** stores what work is running and what happens next. It is operational state, not a shared scratchpad for agents.

Keep these boundaries. Add purpose-built stores for episodes and reusable procedures only when the data shape and lifecycle differ from semantic facts.

## Brain layers

| Layer | Responsibility | Existing foundation / planned work |
|---|---|---|
| Character and interaction contract | Stable tone, values, disagreement style, uncertainty and limits | Add an editable, versioned persona/configuration; do not hide all behavior in an unreviewable prompt string. |
| Working context | Current turn, recent conversation, task state, relevant tool results and bounded context window | Currently `run_turn` receives the current prompt and session ID, but no prior-turn list. Build context on the server from validated session history, not from a client-asserted transcript. |
| Semantic memory | Durable user/project facts and preferences | Existing hybrid store; fix scope defaults and add a reviewable extraction path. |
| Episodic memory | What happened, when, and what changed in a conversation or mission | Add dated, searchable summaries linked to source trajectory/mission IDs. Keep raw telemetry intact. |
| Procedural memory | Reusable, reviewed ways of doing a task | Add versioned skill/template records with explicit inputs, outputs, allowed tools and required approvals. A skill never grants new capability. |
| Retrieval and provenance | Select relevant context and show where it came from | Combine scope, relevance, recency, confidence and status; keep source references attached through response generation. |
| Reflection and consolidation | Turn interaction history into candidate memories and episodes | Use deterministic filtering plus an optional configured model. Produce candidates; do not silently convert guesses into facts. |
| Feedback and evaluation | Capture what Dhruv corrected and verify future behavior improves | Extend explicit ratings with correction reasons and a versioned conversation evaluation set. Keep reviewed data distinct from raw logs. |
| Reasoning and routing | Choose deterministic code, local model, or a bounded external call | Reuse EngineRouter/Ollama/provider budget seams after auditing them. Separate provider failover from deliberate reasoning escalation. |
| Action and execution | Turn an agreed goal into tools/tasks and verify the result | Reuse missions, agents, tools, nodes and approval gates. The brain cannot bypass them. |

## Request lifecycle

```text
Input from web / Telegram / Android / voice
  -> validate session and classify chat vs task
  -> load the versioned character and behavior contract
  -> assemble bounded recent turns, current task state and scoped retrieved memory
  -> label each context item with source, timestamp, confidence and sensitivity
  -> choose a deterministic procedure, local model, or permitted one-shot escalation
  -> answer, ask, disagree with reasons, or request an approved action
  -> record the trajectory and provider/tool evidence
  -> offer memory candidates and collect explicit feedback
  -> scheduled consolidation creates linked episode summaries and reviewed candidates
```

The fast conversational path must remain fast; a greeting must not create a mission. Complex requests may create a mission only through the existing scheduler. Context must be assembled per session/task from explicit scope and dependencies. Do not make a global mutable “Jarvis state” object that lets one mission read another's private context.

## Memory model and rules

### Types

1. **Working context:** recent turns and current task facts; short-lived and bounded. The durable trajectory log remains the source of truth for what was said.
2. **Semantic facts:** stable user and project facts, preferences, constraints and corrected beliefs. Continue using `memory_entries` unless implementation evidence shows the schema cannot support a needed invariant.
3. **Episodes:** dated summaries of meaningful conversations/missions, with source IDs, time range, participants/channels, summary confidence and retention metadata. Searchable, correctable and deletable.
4. **Procedures:** versioned user-approved task recipes. Store required inputs, preconditions, tool allowlist, capability/risk expectations, success criteria, provenance and last-used outcome. Re-check permissions every run.
5. **User-state signals:** explicit mood check-ins are reliable user-provided context. Language-derived mood is uncertain, ephemeral and never written as a durable mental-health fact without Dhruv's explicit request.

### Extraction and correction

- A model's extraction is a proposal, not ground truth. It must quote or point to the source turn and state confidence.
- Default first release: show candidate memories for review. Do not auto-write sensitive, health, relationship, financial, identity or inferred emotional data.
- A direct user correction can supersede the prior fact while retaining both versions and provenance.
- Distinguish a preference from an objective fact, a plan from a commitment, and a hypothesis from a confirmed result.
- Memory write/forget stays behind the existing tool policy and audit. User inspect/correct/delete stays available.
- Expiration and decay affect ranking; do not delete source evidence merely because a summary was consolidated.

### Retrieval and scope safety

- An omitted scope must have a safe, explicit meaning. Never let an empty scope implicitly mean “all scopes” in mission-agent tools.
- A mission can retrieve its own scratch entries and explicitly permitted user/project facts; it cannot retrieve another mission's private entries.
- A regular user conversation may retrieve allowed user and project facts. Private/sensitive records require deliberate policy and should not be added to every prompt.
- Filter before ranking; do not rank a broad corpus and hope the model ignores unrelated/private entries.
- Preserve source ID, timestamp, scope, sensitivity, confidence and supersession state with every retrieved item.
- Do not claim a memory was used unless it was included in the constructed context.

## Collaboration behavior

Jarvis should be a thoughtful partner, not a yes-machine. It may challenge Dhruv when the available evidence, arithmetic, constraints or prior explicit decisions conflict with a claim. A useful challenge should:

1. State the disagreement plainly.
2. Show the evidence or the reasoning step behind it.
3. Label uncertainty and distinguish evidence from inference.
4. Offer a better next step or ask a focused question.
5. Accept correction and update only the relevant preference/fact when justified.

Never simulate emotions as facts, invent sources or capabilities, imply certainty from a low-confidence inference, or turn a disagreement into a personality performance.

## Learning strategy

Use a measured ladder; do not start with fine-tuning.

1. Fix missing/unsafe context and retrieval scope.
2. Tune the editable persona and conversation policies against examples.
3. Capture explicit feedback with reason labels and versioned evaluation cases.
4. Save reviewed successful procedures as reusable skills.
5. Measure local model quality and latency. Use rules for deterministic tasks and Ollama/local inference where it performs adequately.
6. Permit at most one external reasoning escalation per task, within configured provider budgets and with a visible context boundary. Provider outage fallback is a separate mechanism.
7. Consider fine-tuning only after a meaningful set of reviewed, consented examples exists and a holdout evaluation can show improvement. Never train on every raw trajectory by default.

## Delivery sequence

### B0 - Baseline and safety audit

- Reconcile the current branch and actual source of truth before editing. The checkout is dirty and includes an untracked nested `dhruv-ai/` clone; do not delete, reset, switch or bulk-clean it.
- Re-check Claude review findings against current code. Record confirmed, stale, and out-of-scope findings separately.
- Fix/cover the memory scope leakage before adding any broader recall.
- Identify how the nearly finished Gemini mobile app calls chat and memory. Prefer stable API contracts and avoid rewriting app screens that Gemini is already completing.
- Create a small baseline evaluation set before changing model prompts.

### B1 - Grounded conversational context

- Add a versioned character/interaction contract.
- Persist/retrieve bounded recent turns by validated session ID on the server.
- Add a context assembler with per-source caps, scope filters and provenance labels.
- Include relevant user/project memory and explicit current mood only when relevant.
- Make system capability descriptions match the actual connected tools. Chat must not gain arbitrary tool execution as a shortcut.
- Address the synchronous engine call on the async request path if still present; keep the API responsive during slow inference.

### B2 - Memory integrity and review loop

- Close empty-scope and mission isolation paths across memory.search, read, write, API and agent callers.
- Add structured memory candidates with evidence refs and a review/accept/reject/correct/delete path, reusing the existing Memory panel/API surface where practical.
- Track preference vs fact, confidence, sensitivity and expiry without weakening audit/provenance.
- Preserve old versions when corrected.

### B3 - Episodic continuity and consolidation

- Add an episode schema and store; link each episode to source trajectories/missions.
- Add an idempotent scheduled consolidation job with bounded inputs and outputs.
- Write episode summaries and semantic-memory candidates; require review for factual changes.
- Add correction, deletion, retention and re-consolidation behavior. Raw trajectories remain the detailed audit record.

### B4 - Feedback, evaluation and collaborative judgment

- Add compact feedback reasons alongside existing ratings, plus a way to correct a specific remembered fact or response behavior.
- Create 30-50 versioned scenarios spanning continuity, ambiguity, preferences, disagreement, uncertainty, privacy and stale memory.
- Evaluate the composed system: prompt + retrieval + history + selected model, not the model in isolation.
- Add non-fabrication and provenance checks to output evaluation.

### B5 - Procedural memory and bounded task routing

- Save only reviewed, successful mission/task patterns as versioned procedures.
- Match a request to procedures using explicit preconditions; explain when a match is partial.
- Revalidate permissions, budgets, tool availability, approvals and node capabilities at every run.
- Keep external escalation to one bounded call per task and separate it from routine provider failover.

### B6 - Local-first quality and operations

- Exercise configured local inference and offline behavior; report provider/model truthfully.
- Measure routine local completion, user corrections, retrieval precision, escalation frequency, latency and cost.
- Add a reviewable export for fine-tuning candidates only after consent and redaction.
- Make fine-tuning a separate, conditional project; do not block the brain release on it.

## Success criteria for Brain V1

- A follow-up turn can refer to earlier turns in the same session without the client resending untrusted transcript state.
- The assistant recalls an accepted preference across sessions with provenance and does not surface another mission's private scratch memory.
- A correction supersedes the active fact while preserving inspectable history; deletion removes it from retrieval.
- A daily/mission episode is searchable and points back to its source records; repeated scheduler runs do not duplicate it.
- The assistant can say “I think that assumption is wrong because…” with evidence, uncertainty and a constructive next step on evaluation cases.
- Feedback produces measurable changes in evaluation performance without silently changing core safety rules.
- Local vs external provider use is visible and accurate; a task cannot trigger an unbounded escalation loop.
- Mobile app integration uses the same documented API contracts and does not receive provider keys or raw memory database access.

## Outside Brain V1

- Training a frontier model from scratch; claims of consciousness; unconstrained self-modifying prompts or policies.
- Fine-tuning before enough reviewed examples exist.
- General-purpose autonomous browser/coding/desktop execution. Those are tool domains using the brain and need their own safety/evaluation milestones.
- Neuralink/BCI integration. A decoded intent may become another input channel later; it must carry confidence and correction controls and cannot authorize risky actions.
- A graph database or pgvector migration before measured scale justifies it.

## Estimate

For one developer using coding agents actively, expect roughly **20-35 hands-on engineering days** across B0-B6, or about **4-8 calendar weeks** at 15-25 focused hours per week, plus physical-device and integration feedback. A useful B1+B2 milestone can be delivered earlier. Estimate excludes major security remediation outside the brain scope, app-store work and changes required in other repositories. Split into separately reviewable code changes rather than one all-at-once merge.
