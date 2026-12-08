# Blind spots — factors that decide whether the two owner goals land

**Status:** 6 Dec 2026. Written after auditing the 50-series sprints (50–55) against the owner's
two goals: (1) frontier-level personal intelligence grounded in Dhruv's knowledge, and (2) an
agency studio Dhruv-AI can operate end to end. Every item here is **absent from MASTER-PLAN.md,
the SKILLS-CATALOG, and sprints 08–55**. Each is ranked by how badly it hurts if discovered late.

The pattern behind most of them: the plans cover *building capabilities* well, and cover
*operating them under real-world constraints* hardly at all. Approval gates, honest degradation,
and fixture tests are designed. App-review queues, domain reputations, token expiries, media
pipelines, and retrieval quality measurement are not.

| # | Blind spot | Why it is major | Lands in |
|---|---|---|---|
| 1 | **Platform app review is the critical path for social** | Meta app review takes weeks; LinkedIn personal-posting approval is effectively unobtainable; X read tiers are paid. If Dhruv starts the applications when Sprint 53 ships, social sits idle for a month+. The owner steps must start **now, in parallel with all development** | Sprint 59 |
| 2 | **OAuth/token lifecycle** | Connected accounts do not stay connected. Refresh tokens expire, scopes get revoked, passwords change. A silently dead account is worse than no account — every tool must distinguish `expired` from `unconfigured`, and a scheduled job must catch expiry before a scheduled post fails | Sprint 59 |
| 3 | **No media pipeline exists at all** | Every social post that matters has an image or video. The repo has zero image generation, zero asset storage, zero per-platform rendering (aspect ratios, alt text, thumbnails). Sprint 53's publish pipeline would approve a caption and then have nothing to attach | Sprint 58 |
| 4 | **Email deliverability and reputation** | The mail plan covers servers and DNS. It does not cover warmup, bounce/complaint handling, spam-placement monitoring, or list hygiene. Agency outreach that lands in spam burns the `dhruvparekh.in` domain — and the domain is also the personal identity. One bad month of cold outreach can be unrecoverable | Sprint 60 |
| 5 | **Client data isolation is a trust product** | The agency module isolates brands at the store level. But agency operations will hold *client* credentials, *client* audience data, and speak *as* client brands. A cross-brand leak (client A's name in client B's draft) is not a bug — it is the end of the agency. Isolation needs its own fuzzing, per-brand secret separation, and an offboarding that deletes a client completely | Sprint 61 |
| 6 | **Approval fatigue will break the HITL model** | One approval per post/reply/mail was right at 5 actions a week. Agency operation is 30–100 actions a week. Owner intent (8 Dec): **autonomous routine, ask only on majors**. Sprint 55 revised (D-086/D-087) + digest major queue; §A still applies for major UX | Sprint 55 + this memo §A |
| 21 | **Agency bolted on without the brain** | Connectors without assembler/memory/vault/verify/episodes = a dumb scheduler that forgets Dhruv's decisions and invents brand voice | Sprint **66** |
| 22 | **UI-only portals block full automation** | Many ads/analytics/CMS surfaces have weak or gated APIs. Sprint 09 browser is anonymous/disposable — agency needs persistent sandbox profiles + playbooks or autonomy dies at the login wall | Sprint **67** |
| 23 | **Community ops treated as “reply to mentions”** | Real agency work is comments (incl. ads), DMs, hide/delete, report abuse, strikes, stories, SLAs, macros, crisis pause — Sprint 53 deferred almost all of it | Sprint **68** + `SOCIAL-OPS-CATALOG.md` |
| 7 | **Retrieval quality is unmeasured** | "Brain is ready" is currently a feeling. Nothing measures recall@k, hallucinated-memory rate, or how often the right fact was *available but not retrieved*. Without this, Sprint 50/51 improvements cannot be told from noise, and memory pollution (wrong facts compounding) is invisible | Sprint 57 |
| 8 | **Memory pollution** | The review queue prevents *unreviewed* facts, but accepted facts can still be wrong, stale, or contradictory — and every later answer inherits them. Dispute tracking (Sprint 50) catches conflicts; nothing catches confident-wrong | Sprint 57 |
| 9 | **Ops gate never closed** | Postgres suite (P0-3), backup restore drill (O-2), live scheduler verification (O-1) are still open. Everything above is built on a host whose durability has never been proven. A restore drill that has never run is a hope, not a backup | Sprint 56 |
| 10 | **Knowledge freshness has no loop** | "All latest knowledge" is planned as one-time packs and a world feed. There is no scheduled ingestion that keeps domain knowledge current (weekly digest of Dhruv's domains into the vault/packs, with freshness stamps and source diversity) | Sprint 57 |
| 11 | **Crisis controls for published content** | Publishing exists (Sprint 53); *retracting* does not. Delete/edit/hide-post, comment moderation, and an incident runbook ("wrong post went out — first 5 minutes") are unplanned. Every professional social tool has this; its absence shows the moment it is needed | Sprint 59 |
| 12 | **Cost ceilings at agency scale** | The usage ledger exists; per-brand/per-day ceilings for agency operations do not. A marketing agent with 16 tool calls per task, running hourly, is a quota-burning machine. Free-tier quotas (Groq 14,400 req/day) are the binding constraint | Sprint 55 (budgets) + §B here |
| 13 | **Persona conflict: Dhruv vs client brands** | One persona file says "talks like a person" — but the agency agent must speak in *client* voices, and must never blend Dhruv's voice into a client's brand or vice versa. The personal/persona layer needs an explicit "whose voice is this turn in" rule | Sprint 54 (AGY-02) + Sprint 61 |
| 14 | **AI-disclosure and platform policy** | Platforms increasingly label/require disclosure of AI-generated content; undisclosed automation is a ban path on LinkedIn/X. Publishing metadata should record `ai_assisted` and the platform's disclosure requirement, per platform | Sprint 59 |
| 15 | **Contended stores under scheduled load** | The hourly agency loop, mission scheduler, watchers and consolidation all write concurrently. SQLite's single writer is fine at current scale and a lock-storm at agency scale; the dual-dialect rule already forces the design that survives it, but job locking is untested | Sprint 56 |
| 16 | **India DPDP Act exposure** | Personal data of Indian clients/contacts processed by the agency (mail lists, CRM contacts) has a statutory frame now. Retention, erase, and consent surfaces exist (Sprint 28) but were designed for *Dhruv's* data, not client data | Sprint 61 |
| 17 | **Agency UI/schema too thin for real ops** | 28 entities exist but PWA only edits brand/client/draft; CRM/ads/portal/billing absent — "under one roof" fails in the product surface even when APIs exist | Sprints **62–65** |
| 18 | **Paid media and analytics not in the connector plan** | AccessPlatform names Meta/Google Ads and GA; Sprint 53 covers organic social only. Agencies live on ads+reporting | Sprint **64** |
| 19 | **No client-facing principal** | Clients cannot approve content or see reports without full owner access — forces screenshots/Slack and breaks trust automation | Sprint **65** |
| 20 | **Messaging beyond feed comments** | Indian agency work runs on WhatsApp; reviews on Google Business. Neither was in 53–55 | Sprint **65** (+ 53 enum addendum in 62) |

## §A — Approval ergonomics (fold into Sprint 55 execution)

- **Routine = no ping** after brand enablement (D-086). Do not send Telegram cards for routine.
- **Digest majors only:** one card listing N major items with approve / edit / deny.
- **Coded major table** (D-087): complaint/legal, spend, contracts, voice change, crisis,
  cold blasts, policy changes — never auto. Ambiguous → major.
- **Grants still expire** (default 7–30d); renewal is an owner act with the week's audit.
- **Counter-signal:** if >30% of *majors* are denied or heavily edited, tighten classifier /
  caps — weekly review proposes, never silent-widens routine.

## §B — Budget ceilings to add to Sprint 55's grant model

- Per brand per day: max model calls, max tool calls, max `math.run`/verify invocations.
- Per platform per day: max publishes/replies (also the platform-anti-ban ceiling).
- Global kill: total daily LLM spend; exceeding it pauses *agency* actions first, chat never.
- These belong in `standing_grants` as `budget_json`, enforced in `execute_with_grant`.

## §C — What to start as owner steps this week (parallel, zero code)

1. Meta developer app + Instagram Business account conversion (app review lead time).
2. LinkedIn company page + partner program application (expect limited scope).
3. X API tier decision (read tier costs money — decide the budget).
4. Stalwart staging per `MAIL-SERVER-PLAN.md` Phase 0 preflight (AWS credit check, ISP port 25).
5. Postgres 16 install locally (`brew install postgresql@16`) to unblock P0-3 for every sprint.
6. Write the first 10 personal eval questions per domain (EVL-002 is owner work and gates M3).
