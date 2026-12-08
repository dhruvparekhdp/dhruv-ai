# Cursor Sprint 65 — Client Portal, Messaging, Billing, and Reviews

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 61 (trust) and 64 (reports); before
widening Sprint 55 grants to client-facing sends  
**Depends on:** Sprint 61, Sprint 62, Sprint 64 (reports), Sprint 52 (mail), Sprint 53 (optional WhatsApp adapter)  
**Estimate:** 12–16 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** clients see progress and approve work without full Jarvis access; messaging
and money stay in the same system that drafts and publishes.

## Starting point

- Brand isolation and (planned) per-brand keys in 61; no guest/client auth.
- No invoices, time entries, retainers ledger, review inbox, or WhatsApp Business send path.
- Portal must be read-mostly + approval actions — never tool/console access.

**Record decisions before coding:**

- **D-081 · Client portal is a separate principal.** Portal tokens are scoped to one
  `client_id` / brand, capabilities `portal:read`, `portal:approve_content`, `portal:comment`
  only. Passcode owner session is never reused as portal auth.
- **D-082 · Billing records are operational, not a payment processor.** Jarvis stores invoices
  and marks `sent|paid|void` from owner confirmation or webhook from a chosen processor later;
  it does not store raw card numbers. Razorpay/Stripe ids are secret refs.
- **D-083 · WhatsApp Business is an adapter, same risk class as social.publish.** Template
  messages only where Meta requires templates; free-form session messages still approval-bound.

## Tickets

### POR-01 — Portal auth and share links

1. `portal_guests`: client_id, email, name, capability set, invite expiry, last_login.
2. Magic-link or OTP email (uses mail send approval for invite; subsequent OTPs rate-limited).
3. `GET/POST /api/v1/portal/...` routes distinct from `/api/agency/...`; middleware enforces scope.

**Acceptance:** guest cannot read another client; owner APIs reject portal tokens; dual-dialect.

### POR-02 — Portal surfaces

1. Read: project status, deliverables, content awaiting client approval, latest performance report
   (64), upcoming calendar (titles only if `visibility=client`).
2. Actions: approve/request-changes on content (writes Approval with `actor=portal_guest`);
   comment thread per content item.
3. Minimal static portal UI (vanilla, same PWA stack) or dedicated `/portal/` pages — mobile first.

**Acceptance:** Playwright guest journey; request-changes creates revision request without publish.

### POR-03 — Content visibility flags

1. ContentItem / CalendarSlot / Report gain `visibility` (`internal|client`).
2. Default internal; marketing agent must set client visibility explicitly before portal shows it.

**Acceptance:** internal drafts never leak to portal tests.

### MSG-01 — WhatsApp Business + Telegram client threads

1. Extend Sprint 53 adapter family: `whatsapp_business` (Cloud API) fixture + live stub;
   `telegram_client_bridge` for owner-operated client groups (bot posts only after approval).
2. Tools: `messaging.threads`, `messaging.draft_reply`, `messaging.send` (DANGEROUS).
3. CRM Contact `whatsapp` field used for routing; opt-in flag required before outbound.

**Acceptance:** no send without opt-in + approval; fixture transcript tests; unconfigured honest.

### MSG-02 — Review management inbox

1. `agy_reviews`: platform (`google_business|other`), external_id, rating, text, status
   (`new|drafted|replied|ignored`), brand_id.
2. Pull via Google Business adapter when configured; else manual import CSV.
3. `messaging.draft_review_reply` → approval → send via adapter.

**Acceptance:** complaint-class reviews never auto-grantable (aligns with 55 `escalate_complaint`).

### BIL-01 — Retainers, time, invoices

1. `agy_retainers`: client_id, monthly_cents, currency, services JSON, renewal_on, status.
2. `agy_time_entries`: brand_id, project_id, minutes, day, note, billable bool — owner or agent
   *suggestion* only (`agency.suggest_time`); agent cannot invent billable hours as fact without
   owner confirm.
3. `agy_invoices`: number, client_id, lines JSON, cents, tax_cents, status, due_on,
   pdf_path or markdown body, payment_ref secret id optional.
4. Tools: `agency.retainers`, `agency.invoices`, `agency.draft_invoice` (WRITE); send invoice =
   mail draft with PDF/Markdown (approval).
5. UI Settings/Billing tab for owner; portal read of invoices when `visibility=client`.

**Acceptance:** money integer cents; currency required; agent cannot mark `paid`; owner does.

### BIL-02 — Profitability snapshot

1. Per client per month: retainer + invoice sum − (time minutes × internal rate setting) −
   ads spend from MetricEntry (64) − estimated LLM cost from usage ledger tagged brand_id.
2. Tool `agency.profitability(client_id, month)`; Overview health uses it when data exists.
3. Missing inputs → partial snapshot with named gaps (honesty).

**Acceptance:** fixture math golden tests; no silent zero for missing ads spend (show unknown).

### POR-04 — Offboarding hook

1. Portal revoke-all on Sprint 61 client offboarding; invoices retained per retention policy
   with PII minimised; reviews anonymised option.

**Acceptance:** offboarding test extends 61; portal token dies immediately.

## Out of scope

- Full accounting suite, GST e-invoicing filing, autonomous WhatsApp blasts, client shell access.

## Kickoff prompt

```
Implement Cursor Sprint 65 (Client Portal, Messaging, Billing) per
docs/sprints/CURSOR-SPRINT-65-CLIENT-PORTAL-MESSAGING-AND-BILLING.md and CURSOR-SPRINT-RULES.md.
Record D-081–D-083 first. Portal is a separate principal. No card storage. WhatsApp send is
approval-bound. Open a PR; do not merge.
```
