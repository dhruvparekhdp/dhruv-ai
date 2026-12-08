# Cursor Sprint 63 — CRM, Sales Automation, and Client Onboarding

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 62 (deep fields + UI); mail tools from 52 help nurture  
**Depends on:** Sprint 54 (marketing agent + agency tools), Sprint 62 (schema/UI), Sprint 52 (mail draft/send)  
**Estimate:** 9–12 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** sell and onboard without a second CRM — leads, scoring, nurture drafts,
proposals, and handoff into delivery live in Agency Studio.

## Starting point

- `Lead`, `LeadStageHistory`, `Contact`, `Estimate`, `ServiceTemplate`, `AccessItem`,
  `BrandProfile` exist.
- No scoring, forms inbox, drip sequences, proposal PDF/Markdown pack, or competitor watch job.
- Agents must not silently email prospects; send stays approval-bound (or Sprint 55 grant later).

**Record decisions before coding:**

- **D-077 · Inbound forms dial out nothing; Jarvis pulls or receives owner-hosted webhooks.**
  Public form endpoints are rate-limited, passcode-adjacent or signed webhook secret, and never
  execute tools — they only create `Lead` rows.
- **D-078 · Nurture sends are drafts until approved (or granted).** Sequence steps produce
  `mail.draft` / content drafts; they never SMTP themselves outside the existing mail approval path.

## Tickets

### CRM-01 — Pipeline board and scoring

1. Lead board UI (Sprint 62 CRM tab): columns by `LeadStage`; drag updates stage + history note.
2. Deterministic scorer `agency.lead_score(lead_id)`: weights from brand settings (source, value,
   completeness of contact, website present). No ML required; formula documented and tested.
3. Tool `agency.leads` gains filters `stage`, `min_score`, `expected_close_before`.

**Acceptance:** stage drag writes history; score is reproducible from fixtures; isolation holds.

### CRM-02 — Inbound lead capture

1. `agy_form_endpoints`: brand_id, public_slug, fields schema (JSON), webhook_secret_hash,
   enabled, created_at.
2. `POST /api/v1/public/agency/forms/{slug}` (separate router, strict body size, honeypot,
   IP rate limit): creates Lead + Contact; returns 202 with no internal ids leaked beyond
   `received: true`.
3. Optional Zapier/Make-style signed webhook `POST /api/v1/agency/hooks/lead` (authenticated
   as owner integration token — Sprint 46 secret).

**Acceptance:** abuse cases refused; brand isolation; secret never echoed; dual-dialect.

### CRM-03 — Nurture sequences (draft-only)

1. `agy_nurture_sequences` + `agy_nurture_steps`: delay_days, channel (`email|whatsapp_draft`),
   template_id or body_markdown, stop_on_reply.
2. Enrolment links lead_id ↔ sequence; scheduler job `agency-nurture` (hourly) creates **drafts**
   due today and parks send for approval (or queues under grant class `reply_email` only if 55
   exists and owner granted — default: always park).
3. Marketing agent tool `agency.nurture_status(brand_id)`.

**Acceptance:** no SMTP without approval path; stop_on_reply tested with fixture mail thread.

### CRM-04 — Proposal pack from estimate

1. `agency.proposal_draft(estimate_id)` → Markdown (and optional HTML) proposal from
   ServiceTemplate lines + client/brand voice; stored as Template kind `proposal` or vault doc
   under brand path when Sprint 51 vault exists.
2. Status on Estimate: `draft|sent|accepted|rejected` (additive enum).
3. Accepting a proposal (owner action) creates Project + default Tasks from service line checklist
   and seeds AccessItem checklist from a brand onboarding template.

**Acceptance:** accept is idempotent; creates delivery skeleton; nothing bills yet (Sprint 65).

### CRM-05 — Onboarding playbook

1. Brand-level `onboarding_playbook` JSON: ordered checklist (access platforms, brand kit assets,
   voice doc, first campaign, kickoff call notes).
2. UI progress on Client; tool `agency.onboarding(client_id)`.
3. Completing playbook flips client `health` toward green only when access items that require
   credentials are either `not_needed` or linked to connected social/mail accounts (53/52).

**Acceptance:** cannot mark "Instagram granted" complete without connected account when 53 present;
before 53, UI shows checklist-only caveat.

### CRM-06 — Competitor watch (scheduled research notes)

1. Job `agency-competitors` weekly: for each Competitor with `watch_url`, use existing
   `web.fetch` / knowledge path under a mission — **read only** — append ResearchNote with
   sources; never posts.
2. Cap per brand per week; kill switch respects fleet/agency halt.

**Acceptance:** fixture fetch; note cites URL; budget cap enforced.

## Out of scope

- Payment collection (65), ads (64), live WhatsApp send (65), autonomous nurture send without grant.

## Kickoff prompt

```
Implement Cursor Sprint 63 (CRM, Sales, Onboarding) per
docs/sprints/CURSOR-SPRINT-63-CRM-SALES-AND-ONBOARDING.md and CURSOR-SPRINT-RULES.md.
Record D-077/D-078 first. Public form endpoint is create-only and heavily guarded. Nurture
never sends without the mail approval path. Open a PR; do not merge.
```
