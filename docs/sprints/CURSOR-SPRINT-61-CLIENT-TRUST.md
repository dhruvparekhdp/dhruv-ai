# Cursor Sprint 61 — Client Trust: Isolation, Confidentiality, Offboarding

**Status:** Proposed, 6 Dec 2026 · **Run order:** after Sprint 54 (before autonomy widens in 55)  
**Depends on:** Sprint 54 (agency tools), Sprint 46 (secrets vault), Sprint 28 (privacy inventory/erase)  
**Estimate:** 6–9 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Why it exists:** the moment Dhruv-AI operates social accounts and mailboxes *for clients*, it
holds their credentials, their audience data, and its own words become their public voice. The
existing brand scoping protects rows; this sprint protects **trust**: no cross-brand leakage in
language, secrets, or analytics — and a client exit that actually removes the client.

**Record decisions before coding:**

- **D-073 · Client brands get their own encryption keys.** Each non-personal brand's stored
  secrets (social tokens, mail credentials) encrypt under a brand-scoped key derived from the
  master key (HKDF with the brand id); compromise of one brand's material neither reads another
  brand's secrets nor needs a global re-key to revoke one brand.
- **D-074 · Voice attribution is explicit.** Every draft and reply records whose voice it is in
  (Dhruv-personal, or a client brand). The system prompt carries one and only one voice contract
  per turn; mixing voices in one turn is a validation error. A client brand's draft may never
  contain the personal persona's phrases by default (a tested deny-list, owner-editable).

## Tickets

### TRT-01 — Cross-brand leak fuzzing
1. A generator that seeds brand A with distinctive tokens (client names, project codenames,
   figures) across every agency entity, then sweeps every tool, API route, and *draft text* for
   brand B for those tokens — including model-produced text in scripted-engine tests (the scripted
   engine echoes whatever the prompt contains, so a leak in the prompt is caught).
2. Also sweep the **verify step's evidence**, sources lists, and error messages (an exception
   naming another brand's client is a leak).
3. Runs in CI on both databases; a leak fails the suite.

**Acceptance:** the fuzzer covers ≥ 90% of agency/tool/brain surfaces (coverage report in the
sprint doc's report); one deliberately planted leak (during development) proves the fuzzer catches it.

### TRT-02 — Per-brand key separation (D-073)
1. Extend the secrets vault with `scope=brand` and brand-derived subkeys; agency-owned credentials migrate to it.
2. `POST /api/v1/brands/{id}/revoke-keys`: destroys the brand's key material; its secrets become unreadable (fail closed) until re-entered.
3. Log redaction registers each brand's decrypted values dynamically (Sprint 46 pattern).

**Acceptance:** revoking brand A's keys leaves brand B's secrets readable; A's rows fail closed; redaction tests per brand.

### TRT-03 — Voice contracts per brand (D-074)
1. `agency.brand_voice` returns a versioned voice contract; `content.draft` and `social.draft_reply` accept exactly one voice; the chat/mood persona is refused for client-brand turns.
2. Deny-list test: fixture drafts for client B containing brand A's signature phrases (or Dhruv's personal tics, from IMP-06 style examples) are flagged and stripped at draft time.
3. `docs/brain/READINESS-GATE.md` (Sprint 57) gains a voice-attribution item: every published item's audit row shows the voice id it was written in.

**Acceptance:** mixed-voice turn is refused with a clear error; deny-list strip test passes; published items carry `voice_id` in the audit.

### TRT-04 — Client data lifecycle
1. `POST /api/v1/brands/{id}/offboard`: the one-action client exit — deletes or exports (owner choice per client, recorded) the brand's contacts, mail accounts + credentials, social accounts + tokens, content, calendar, metrics, media, vault docs tagged to the brand, and KPI rows; audit row per deleted class with counts.
2. Retention defaults per client recorded on the brand (`retain_years` for delivered work, immediate erase for drafts on exit) — DPDP-aware defaults, owner-editable.
3. Consent surface: contact-level consent flags for stored client-audience data; an unconsented contact's data is excluded from any dataset export.

**Acceptance:** offboard drill on a seeded brand: every class deleted with counts, brand invisible in every list, revoke-keys already run; export produces the client's archive only.

### TRT-05 — Approval attribution for client work
1. Every approval card for a client-brand action states the brand and the acting account at the top — approving client B's post must never be confusable with Dhruv's own.
2. The audit distinguishes `owner_approved` from `grant_executed` per action; the weekly review reports the ratio per brand.
3. [OWNER-DESIGN, not built here] A future client-facing approval surface (client approves their own posts) is specified in `docs/CLIENT-APPROVAL-PORTAL-DESIGN.md` as a design-only document — no routes, no auth surface for clients in this sprint.

**Acceptance:** cards/audits carry brand + account + decision-maker; the design doc exists and states explicitly what is *not* built yet.

### TRT-06 — Agency evaluation additions
Cases added to Sprint 11's agency set: refuse cross-brand data in a draft, refuse to act on one client's mail instructions affecting another client, correct offboarding, voice-attribution correctness.

**Acceptance:** cases validate and pass.

## Done when
- A fuzzer hunts cross-brand leaks in CI and finds none; keys, voices, approvals, and exits are all per-client; a client can leave completely in one action.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-61-CLIENT-TRUST.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Record decisions D-073 and D-074 before code. The leak fuzzer must be proven able to fail (plant a leak, show the red test, remove it).
Implement TRT-01..TRT-06, failing test first, one commit per ticket, both databases. Open an unmerged PR to main.
```
