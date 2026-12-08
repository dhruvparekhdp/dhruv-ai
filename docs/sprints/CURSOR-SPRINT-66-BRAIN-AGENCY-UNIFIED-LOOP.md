# Cursor Sprint 66 — Brain ↔ Agency Unified Loop

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 50–51 and 54; parallel-friendly with 55 once tools exist  
**Depends on:** Sprint 50 (context assembler, verify, memory v2), Sprint 51 (vault/graph), Sprint 54 (marketing agent + agency tools), Sprint 13 continuity pieces where merged  
**Estimate:** 8–11 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** Dhruv-AI is one mind — agency work uses the same brain, memory, vault, verify,
and episode machinery as personal chat. No second brain for clients; no orphan agency loop that
forgets what Dhruv decided yesterday.

## Problem

Sprints 53–65 can ship connectors and CRM while still leaving agency as a bolted-on module: drafts
that ignore memory, briefs that ignore vault, missions that do not write episodes, and a marketing
agent that never runs through the chat context assembler. The owner wants **entirely autonomous
routine operation** grounded in *everything* Jarvis already knows.

## Record decisions before coding

- **D-084 · Agency turns use the same brain pipeline as chat.** Every scheduled or mission agency
  act assembles context via the Sprint 50 assembler (persona **or** brand voice — never both mixed
  in one turn per D-074), retrieves memory + vault + prior episodes for that `brand_id`, runs
  verify on outbound text, and may escalate once to the deep model under `JARVIS_DEEP_*` caps.
- **D-085 · Agency outcomes feed memory as candidates, never silent facts.** Published posts,
  client decisions, KPI snapshots, and owner overrides become `memory` / vault candidates with
  provenance (`source=agency_ops`, `brand_id`, content hashes). Acceptance still follows memory
  review rules — autonomy does not mean unreviewed personal-memory writes about Dhruv.

## Tickets

### BRN-AGY-01 — Brand-scoped context pack

1. `brain.agency_context(brand_id, intent)` returns a single fenced pack:
   - brand voice vault doc + 3–5 example posts (51 / 54);
   - open projects, due deliverables, this week's calendar;
   - last N episodes tagged `brand:<id>` (continuity);
   - disputed/important memories scoped to that brand or `project:<client>`;
   - active standing grants + halt state (55);
   - what is **unconfigured** (honest gaps).
2. Marketing agent and `agency-ops` job **must** call this (or the assembler that embeds it) before
   draft/plan/reply — enforced in runner tests, not prompt hope.

**Acceptance:** scripted test: missing voice → pack says so; cross-brand episode never appears;
  unconfigured Instagram named explicitly.

### BRN-AGY-02 — Wire assembler + verify into agency writes

1. `content.draft`, `social.draft_reply`, `mail.draft` (brand), `agency.proposal_draft`,
   performance narrative (64) all run Sprint 50 verify: unsupported claims stripped or flagged.
2. `ai_assisted=true` and evidence list persisted on the content/mail row.
3. Deep escalate (`brain.escalate`) allowed once per agency task when verify fails or confidence
   low — same daily cap as chat; label in audit.

**Acceptance:** invented statistic cannot survive into saved draft; escalate increments shared counter.

### BRN-AGY-03 — Memory and vault write-back

1. After successful publish / accepted client approval / weekly report: enqueue memory candidates
   (`category=agency_event|client_fact|preference`) and optional vault append under
   `Dhruv-Vault/agency/<brand_slug>/log/YYYY-MM-DD.md` (append-only, owner-readable).
2. Owner overrides ("never use that headline style") → high-importance memory candidate + voice
   doc patch proposal (not silent rewrite of the vault).
3. Privacy erase (28/61) deletes brand-tagged candidates and vault subtree.

**Acceptance:** publish fixture creates candidate with provenance; erase removes it; no write of
  secrets/tokens into memory.

### BRN-AGY-04 — Episodes and "what happened for client X"

1. Each `agency-ops` run and each marketing mission closes an episode: goal, tools, outcomes,
   grants used, escalations to owner.
2. Chat: "what did we ship for brand X last week?" answered from episodes + MetricEntry, cited.
3. Tool `agency.history(brand_id, range)` READ.

**Acceptance:** isolation — brand B history call cannot see brand A episode text.

### BRN-AGY-05 — Unified morning / evening agency brief

1. Morning brief agency section (54) expands: autonomous actions taken overnight, majors waiting,
   memory candidates pending review, connector health.
2. Optional evening digest (Telegram): same, capped length; suppressed if halt or zero activity.
3. Brief generation uses assembler + `math.run` for totals — no model arithmetic on money/KPIs.

**Acceptance:** idempotent per date; majors list matches autonomy queue (55); empty brands omitted.

### BRN-AGY-06 — Planner and chat ladder integration

1. Chat intents: "run the agency", "draft this week's posts", "handle client mail" → mission to
   `marketing` / `operator` with brand from context or explicit ask once.
2. Assistant allowlist gains read agency tools; send/publish stay off assistant — only via
   grant executor or parked approval.
3. Departments doc: agency is not a separate product; it is a department of the same brain.

**Acceptance:** planner fixtures route correctly; assistant cannot call `social.publish` directly.

### BRN-AGY-07 — Eval cases (brain+agency)

10 cases: retrieve correct brand voice, refuse cross-brand memory, verify strips bad stat,
episode recall, major vs routine classification handoff (with 55), halt visible in context pack,
unconfigured platform honesty, vault example citation, deep-escalate once, memory candidate after publish.

**Acceptance:** Sprint 11 schema; offline runner green.

## Out of scope

- Changing which actions are autonomous (Sprint 55 / D-086).
- Live platform credentials.

## Kickoff prompt

```
Implement Cursor Sprint 66 (Brain ↔ Agency Unified Loop) per
docs/sprints/CURSOR-SPRINT-66-BRAIN-AGENCY-UNIFIED-LOOP.md and CURSOR-SPRINT-RULES.md.
Record D-084 and D-085 in DECISIONS.md before code. Agency must not grow a second context path.
Open a PR; do not merge.
```
