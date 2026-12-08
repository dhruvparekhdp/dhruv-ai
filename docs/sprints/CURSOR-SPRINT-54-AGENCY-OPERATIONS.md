# Cursor Sprint 54 — Agency Operations: Agents, Content Pipeline, Client Mail

**Status:** Proposed, 6 Dec 2026 · **Run order:** 5th of the 50-series (after Sprints 50–53)  
**Depends on:** Sprint 50 (brain core), Sprint 51 (vault/packs), Sprint 52 (mail tools), Sprint 53 (social connectors), Sprint 32 (agency studio stores — merged: 28/28 entities implemented, `app/agency_gaps.py` `MISSING` is empty)  
**Estimate:** 9–12 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** Dhruv-AI *operates* the agency: knows the clients and calendar, drafts on-brand content, plans the week, answers client email, and reports results. Outbound tools exist here; **Sprint 55** decides autonomous routine vs major-ask. **Sprint 66** wires brain/memory/vault into every draft.

## Starting point (verified 6 Dec 2026)

- The agency data layer is complete: 28 entities with stores, routers, and isolation tests (`tests/test_agency_isolation.py`); `app/agency_gaps.gaps()` returns an empty `missing`.
- **No agent or tool can reach any of it.** `app/tools/` has no agency module; `SKILLS-CATALOG.md` still lists "Agency operations — Missing link: module exists, no agent reaches it".
- Content workflow exists (`agency/workflow.py`: draft → review → approved → scheduled → published) but nothing generates drafts and nothing publishes (Sprint 53 adds the publish path).
- Sprint 15's `BIZ-01..BIZ-07` tickets were never executed.

## Tickets

### AGY-01 — Read-only agency tools
1. `app/tools/cloud/agency.py`: `agency.overview(brand_id)`, `agency.clients`, `agency.projects`, `agency.deliverables`, `agency.calendar(brand_id, range)`, `agency.estimates`, `agency.leads(stage?)` — all READ/SAFE, brand-scoped through `agency/scope.py` (the tool passes `brand_id` supplied by the mission/chat context, never lets the model pick another brand's id: the store functions already enforce isolation — keep that and test it from the tool layer too).
2. Each result names what is not stored rather than returning empty silence (honesty rule).
3. Wire into `assistant.yaml`; the marketing agent (AGY-03) gets the full set.

**Acceptance:** isolation tests extended to the tool layer: a tool call with another brand's id is refused; "what's due this week for brand X?" answered from fixtures with sources.

### AGY-02 — Brand voice from the vault
1. Brand profile gains `voice` fields consumed by drafting: tone, do/don't lists, signature phrases, per-channel quirks (stored in `BrandProfile` or a vault doc referenced by it — prefer the vault doc so Dhruv edits Markdown).
2. `agency.brand_voice(brand_id)` READ tool returns the rendered voice contract, which the drafting prompt includes as reference (fenced, like memory).
3. Example posts come from the vault/content pack (3–5 retrieved examples per draft), cited in the draft's sources.

**Acceptance:** a draft produced in a scripted-engine test cites the brand-voice doc and example posts; a brand with no voice profile drafts with an explicit "no voice profile — using neutral tone" note instead of inventing one.

### AGY-03 — The `marketing` agent (one new agent, YAML only)
```yaml
id: marketing
name: Marketing Agent
description: Agency content, campaigns, client communication drafts.
tools: [agency.overview, agency.clients, agency.projects, agency.deliverables,
        agency.calendar, agency.leads, agency.estimates, agency.brand_voice,
        content.draft, content.plan, mail.search, mail.read, mail.thread, mail.draft,
        social.feed, social.mentions, social.draft_reply,
        vault.search, memory.search, memory.propose, knowledge.lookup,
        web.search, web.fetch, math.run, brain.escalate]
# Sprint 66 adds agency.history + mandatory context pack before draft/plan.
# send/publish are NOT on this allowlist — only the grant executor (55) may call them.
capabilities: [READ, WRITE]
model_preference: fast
budget: {max_tokens: 40000, max_seconds: 180, max_tool_calls: 16}
```
1. Add `docs/architecture/DEPARTMENTS.md` mapping departments → agents (assistant, research, engineer S14, **marketing**, analyst, operator) — six departments, six agents, no agent zoo.
2. Update the planner roster so "draft next week's Instagram posts for brand X" plans to `marketing`.

**Acceptance:** scripted planner test assigns a content brief to `marketing`; the agent's tool allowlist contains no send/publish tool.

### AGY-04 — `content.draft`
1. Input: brief, channel, brand. Output: a `ContentItem` row at `status=draft` with revisions, linked `idea_id`/`campaign_id`, and the evidence list (voice doc + example posts + pack sources) stored with it.
2. Uses Sprint 50's verify step: claims in a draft (stats, dates, product facts) must be supported by collected evidence or be marked; unsupported claims are stripped before the draft is saved.
3. Channel template validation runs at draft time (character limits), so review sees a platform-legal draft.

**Acceptance:** draft saved with sources and revisions; nothing publishes; verify step runs; a 2,200-character Instagram caption is refused at draft time with the limit stated.

### AGY-05 — `content.plan` (calendar proposals)
1. Proposes slots for `weeks` ahead from: existing deliverables, campaign date ranges, and per-channel cadence rules stored on the brand profile (e.g. instagram 4/week, linkedin 2/week).
2. Output is a **proposal list**. In `manual` autonomy mode, accepting is an owner/mission step. In Sprint 55 `autonomous` mode, `content_plan_apply` may accept proposals that stay inside cadence and conflict rules — still audited.

**Acceptance:** a fixture proposal respects cadence and avoids conflicts; manual mode writes nothing until accepted; acceptance is idempotent.

### AGY-06 — Client email operations (uses Sprint 52)
1. Per-brand mail account mapping (`mail_accounts.brand_id`): client mail for a brand is searchable/threadable by the marketing agent; drafts are stored and sent only on approval (MAIL-E3 mechanics, unchanged).
2. Estimate/quote emails: an `Estimate` in `draft` can generate a mail draft whose figures are filled server-side from the stored lines (Sprint 17 placeholder rule — money never passes through the model twice).
3. Client-facing tone guard: drafts addressed to client contacts get a stricter system-prompt addendum (no internal notes, no other clients' names — a leak test asserts another brand's name cannot appear).

**Acceptance:** quote mail contains exactly the stored totals; cross-brand leak test fails the sprint if violated; sends remain approval-gated.

### AGY-07 — Agency daily brief
1. Extend the morning brief with an optional agency section per active brand: leads moved this week, deliverables due, today's calendar, unread client mail count, pending content approvals.
2. Unconfigured brands contribute nothing; the section states what is configured.

**Acceptance:** brief tests with a seeded demo brand; idempotent per date.

### AGY-08 — Agency evaluation cases
10 owner-reviewable cases: weekly plan, on-brand draft, lead-stage summary, quote explanation from stored figures, refuse to post without approval, refuse another brand's data.

**Acceptance:** cases validate against Sprint 11's schema; rubric grading wired to the Sprint 11 runner.

## Out of scope
- Ads management (Google/Meta Ads writes) — read-only metrics only; a later sprint after publish is proven.
- Billing/invoicing integrations.
- Any autonomous posting (Sprint 55 decides, owner approves).

## Done when
- "Draft and schedule next week's content for brand X, and tell me who hasn't replied" runs end-to-end: plan proposed, drafts saved with sources, calendar slots created on acceptance, client mail triaged, nothing sent or posted without an approval record.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/MASTER-PLAN.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-54-AGENCY-OPERATIONS.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Implement AGY-01..AGY-08, failing test first, one commit per ticket, both databases. Brand isolation is enforced at the store AND the tool layer. Nothing publishes, posts, or sends without the existing approval gate. make check + Postgres 16, then docs/sprints/reports/SPRINT-54-REPORT.md. Open an unmerged PR to main.
```
