# Cursor Sprint 60 — Email Deliverability and Agency-Scale Mail Operations

**Status:** Proposed, 6 Dec 2026 · **Run order:** after Sprint 52 (mail tools exist)  
**Depends on:** Sprint 52 (send on approval), Sprint 56 (monitoring), owner's Stalwart staging  
**Estimate:** 6–9 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Why it exists:** the mail plan stops at "mail server works". It never covers the part that
actually fails in the field: **deliverability**. Agency outreach from `dhruvparekh.in` that lands
in spam damages the domain that also carries Dhruv's personal identity — and a damaged domain
reputation is measured in months to repair. This sprint makes sending *measurable and
self-limiting* before volume ever ramps.

**Record decision before coding:**

- **D-072 · Sending volume is earned, not configured.** Per-account daily/hourly send caps start
  low and rise only on evidence (bounce and complaint rates below thresholds for N days). Caps
  live in the account row, are owner-changeable, and the outreach volume never exceeds the
  evidence. There is no "bulk mode" — the agency does relationship mail, not campaigns, until a
  dedicated sending domain exists (owner decision, out of scope here).

## Tickets

### DEL-01 — Bounce and complaint processing
1. `app/mail/delivery.py`: parse bounce DSNs (NDR mails to the return-path) and complaint feedback-loop messages into `mail_delivery_events` (`event`: `bounce_hard|bounce_soft|complaint|delayed`, `recipient`, `message_id`, `at`, `detail`).
2. Suppression list: a hard bounce or complaint suppresses that recipient for that account (write refused at `mail.send` time with the reason). Suppression is per-account, inspectable, and owner-clearable.
3. Soft bounces count toward a per-recipient retry budget (3 strikes → suppressed).

**Acceptance:** fixture bounce mails of each class are parsed and recorded; a suppressed recipient refuses to send; owner clear works; both databases.

### DEL-02 — Deliverability scorecard
1. Daily per-account scorecard (computed in Python): sent, delivered (1−bounce), bounce rate, complaint rate, reply rate, spam-folder signals where observable.
2. Alert rules: bounce rate > 2% or complaint rate > 0.1% (industry-standard ceilings, configurable) file an alert and **automatically halve the account's daily cap** until the owner intervenes.
3. Shown in the mail panel and the agency brief; the scorecard is a table, never a model summary.

**Acceptance:** thresholds fire exactly at the boundary (strictly-greater rule like D-039); cap halving is audited; unconfigured accounts show `unavailable`.

### DEL-03 — Authentication monitoring
1. Weekly job: query DMARC aggregate reports (IMAP folder or an ingest address), verify SPF/DKIM/DMARC alignment for `dhruvparekh.in`, and store a `dns_mail_checks` row.
2. Alert on: DMARC policy mismatch, DKIM selector expiring/expired, SPF record containing unexpected includes (a compromise signal).
3. [OWNER] publishes the records at the authoritative DNS provider per `MAIL-SERVER-PLAN.md` Phase 3 — Jarvis verifies and alerts; it does not edit DNS.

**Acceptance:** fixture DMARC reports parsed; a mis-alignment fixture files the alert; the check is idempotent per week.

### DEL-04 — Warmup schedule
1. `mail_accounts` gains `warmup_stage` (day counter) and a per-stage cap table (e.g. day 1–5: 5/day; 6–14: 10/day; 15–30: 20/day; then evidence-based).
2. `mail.send` enforces the stage cap like any other limit; the scorecard tracks warmup progress.
3. Warmup requires *engaged* recipients (replies move the stage faster; bounces pause it). The state machine is explicit and audited — no silent jumps.

**Acceptance:** the stage machine transitions only on its rules; a bounce during warmup pauses advancement; caps enforced at send.

### DEL-05 — Reply-classification quality
1. The triage labels from MAIL-E4 get measured: a labeled fixture set (≥100 messages: interested / not-interested / needs-info / client / internal / spam) scored on each triage run.
2. Misclassification of `client` or `needs-info` as `spam` is a hard fail in CI fixtures — those are the costly directions.
3. Classification confidence below threshold routes to the owner's review queue instead of a label.

**Acceptance:** fixture set scored with reported precision/recall per class; the two costly directions are asserted; low-confidence routes to review.

### DEL-06 — Outreach guardrails
1. A first-contact mail to a new address is always approval-gated **even inside a grant** (Sprint 55's `reply_email` class covers replies to existing threads only — first contact is its own class, `outreach_first`, default closed).
2. Templates: outreach drafts must cite a real trigger (their post, their site page fetched via `web.fetch` — evidence attached) — a draft that personalises from invented facts is refused by the verify step.
3. Frequency capping per recipient-domain (max 1 first-contact per domain per 14 days) tracked in `mail_delivery_events`.

**Acceptance:** first contact without a grant queues for approval; a fabricated-personalisation draft is stripped by verification; the domain cap blocks a second touch.

## Owner steps
- Stalwart staging live (Phase 1 of the mail plan) with SPF/DKIM/DMARC published.
- Decide whether agency outreach ever shares `dhruvparekh.in` or gets a separate domain (recommended: separate, later).
- Review the default caps before first live use.

## Done when
- Sends are capped by evidence, bounces suppress cleanly, deliverability is a daily number with alerts, and first-contact outreach is gated separately from replies.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, docs/MAIL-SERVER-PLAN.md, and docs/sprints/CURSOR-SPRINT-60-EMAIL-DELIVERABILITY.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Record decision D-072 before code. Everything runs against fixture servers; owner DNS/server steps are listed, never faked.
Implement DEL-01..DEL-06, failing test first, one commit per ticket, both databases. Open an unmerged PR to main.
```
