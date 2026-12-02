# Cursor Sprint 15 — Business Skills: Agency, Content, E-commerce

**Status:** Proposed, 1 Dec 2026 · **Run order:** 18th · **All-in-one stage:** S12  
**Depends on:** Sprints 10 (knowledge packs), 12 (persona, sources), 32 (agency studio completion) merged  
**Estimate:** 6–9 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Frontier-level help in three of Dhruv's core domains, using his own data. **Nothing is published or sent without his approval.**

## Starting point (verified 1 Dec 2026)

- **Agency module** (`agency/`): 44 API routes, with seeded brands. **No agent or tool can reach it.** The external review says 15 of 28 entities have no store or router (Sprint 32 completes those).
- **Content:** no content tools; the model writes freely.
- **E-commerce:** nothing exists. The platform is not chosen [OWNER].

## Tickets

### BIZ-01 — Read-only agency tools

`agency.clients`, `agency.projects`, `agency.deliverables`, `agency.calendar` and `agency.estimates` read the existing stores. All are policy READ and brand-scoped, using the module's isolation rules (`agency/scope.py`). Each tool says which entities are not yet implemented, rather than returning empty.

**Acceptance:**
- The agency isolation tests stay green.
- Tools refuse writes.
- "What's due this week for brand X?" is answered from fixtures with sources.

### BIZ-02 — Departments mapped to agents, not an agent zoo

The handoff lists six departments. Map them to a small set of agents in `docs/architecture/DEPARTMENTS.md`:

| Department | Agent |
|---|---|
| Executive Assistant | `assistant` |
| Research | `research` |
| Software Engineering | `engineer`, Sprint 14 |
| Marketing | new `marketing` |
| Business Intelligence | `analyst`, existing trading analysts plus agency reads |
| Automation and Operations | `operator` |

Add only the `marketing` YAML agent (tools: `agency.*`, `knowledge.search` with the content and agency packs, `content.draft`, `python.run`). Update the planner roster.

**Acceptance:** the planner assigns a content brief to `marketing` in a scripted test.

### BIZ-03 — `content.draft`

- **Input:** brief, channel (Instagram, LinkedIn, YouTube script, blog, email), brand.
- **Uses:**
  - the persona plus a **brand voice** section from the agency brand profile;
  - 3–5 example posts retrieved from the content pack.
- **Output:** saved as a reviewable content item (`agency` content tables, status `draft`), with the sources used.
- **Never posts.** Policy INTERNAL_WRITE.

**Acceptance:** the draft is saved and linked, and its sources are listed. A test asserts no outbound call to any social platform exists.

### BIZ-04 — Content calendar planning

`content.plan(brand, weeks)` proposes calendar slots from:
- existing deliverables;
- campaign dates;
- channel cadence rules in the brand profile.

The output is a proposal for review, never written to the calendar automatically.

**Acceptance:** a proposal for a fixture brand respects cadence; nothing is written until accepted.

### BIZ-05 — E-commerce from the pack

Questions about store SOPs, suppliers and products are answered from the `ecommerce` pack with citations. When the pack is empty, Jarvis says so and suggests what documents to add.

**Acceptance:** cited answer from fixtures; an honest empty-pack reply.

### BIZ-06 — E-commerce platform integration design [OWNER decision first]

When Dhruv names a platform (Shopify, WooCommerce, Amazon Seller, Meesho or another), write `docs/integrations/ECOMMERCE-<platform>.md`:
- read-only API scopes;
- an order, product and inventory read tool design;
- rate limits;
- a free-tier check.

Implementation becomes its own sprint. Until then, file a `skills.request`.

### BIZ-07 — Evaluation cases

Add 10 cases each for agency, content and e-commerce to Sprint 11's sets, as owner-reviewed drafts.

## Out of scope

- Posting to social platforms.
- Sending client mail (Sprint 19 with approval).
- Payments.

## Done when

- Agency questions are answered from the module.
- On-brand drafts land as review items.
- E-commerce questions cite the pack or say it is empty.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-15-BUSINESS-SKILLS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Add at most one new agent (`marketing`). Nothing publishes, posts or sends. Agency tools respect brand isolation. Ask Dhruv for the e-commerce platform before BIZ-06.
