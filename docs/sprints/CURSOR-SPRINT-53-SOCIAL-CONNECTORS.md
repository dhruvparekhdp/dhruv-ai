# Cursor Sprint 53 — Social Connectors: Read, Engage, Publish-on-Approval

**Status:** Proposed, 6 Dec 2026 · **Run order:** 4th of the 50-series (after Sprint 52; Sprint 46 secrets vault required for credentials)  
**Estimate:** 10–14 engineering days (+2–3 if SOC-08 addendum platforms are in the same PR)  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** "an agency studio where Dhruv-AI controls social media to the fullest — marketing, content posting, replying." Nothing in this sprint posts autonomously: publishing always rides the approval gate, and the autonomy dial (Sprint 55) starts fully closed.  
**Follow-ons:** media (58), connector lifecycle (59), **community/moderation/DMs (68)**, operator UI (62), WhatsApp/reviews (65), ads (64).  
**Gap analysis:** [`AGENCY-STUDIO-GAP-ANALYSIS.md`](AGENCY-STUDIO-GAP-ANALYSIS.md) · **Full ops checklist:** [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md) (53 is publish+mentions only; 68 covers the rest).

## Starting point (verified 6 Dec 2026)

- `agency/models.py` defines `ChannelKind` (blog, newsletter, linkedin, instagram, x, youtube, facebook, website, google_ads, podcast), `AccessPlatform`, and `AccessStatus` — **naming a platform is metadata; nothing connects to any network.**
- `agency/channel_migrate.py` and `agency/template_seed.py` seed per-platform templates and character limits. Templates/limits are reusable as publish validators.
- `agency/onboarding.py` tracks the access checklist (`requested | granted | not_needed`) — `granted` is a label, not a credential.
- No social API client, OAuth flow, credential store, publish pipeline, or engagement reader exists anywhere in the repo.
- Secrets: Sprint 46's `secret_entries` (or `provider_secrets` until it lands) is the credential home. **OAuth tokens are secrets** and follow the same rules: encrypted at rest, never logged, never in a prompt, never in a trajectory.

## Hard platform facts the design must respect (do not design around them)

| Platform | Programmatic publish | Reading engagement | Notes |
|---|---|---|---|
| LinkedIn | API exists but **member/personal posting approval is effectively unobtainable**; company-page posting needs an approved organisation app | limited | Company-page posts via approved app only |
| Instagram / Facebook | **Meta Graph API** with a Facebook Login app review; content publishing permissions are app-review gated | comments/mentions readable via Graph | Business/creator accounts only |
| X | API tiers; free tier is write-limited; read is paid-tier | limited | Budget decision is owner's |
| YouTube | Data API v3: uploads via OAuth with quota; comments readable | yes | Quota units are the limit |

Consequence: **every connector is built behind an adapter interface with a fixture/mock implementation**, so development never blocks on app review, and each real platform is switched on by the owner supplying credentials. An unconfigured platform reports `unconfigured` — never a simulated post.

**Record decisions before coding:**

- **D-066 · Social publishing is a DANGEROUS policy action.** Exact body, media hashes, account, and schedule are bound and audited. There is no agent-level bypass. Sprint 55 standing grants (D-086 autonomous routine) may execute pre-validated publishes without a *per-item* owner ping; majors and halt still override. Until a brand is enablement-ceremonied, every publish parks.
- **D-067 · One adapter contract, per-platform implementations.** `app/social/` defines the adapter interface (`auth_status`, `read_feed`, `read_mentions`, `publish`, `metrics`); each platform is a module behind it. Tests run against fixture adapters; live adapters activate only with stored credentials.

## Tickets

### SOC-01 — Connected accounts model
1. `app/social/store.py`: `social_accounts` (dual-dialect): `account_id`, `brand_id` (agency brand scoping, reusing `agency/scope.py`), `platform` (reuse `ChannelKind` values), `handle`, `auth` (`unconfigured|connected|expired|revoked`), `credential_secret_ids` (JSON of secret refs), `scopes` (JSON), `connected_at`, `last_synced_at`, `notes`.
2. Link to `agency` channels: a `Channel` row may carry `account_id`; the access checklist item flips to `granted` only when `auth=connected`.
3. Health: `/api/v1/system` integrations gains `social: <n connected> / <n named>` — visibility rule.

**Acceptance:** CRUD + brand-isolation tests on both databases; a secret ref never resolves into any API response or log.

### SOC-02 — Adapter contract + fixture adapters
1. `app/social/base.py`: the adapter interface and result envelopes (`PostResult{platform_post_id, url, at}`, `Mention`, `FeedItem`, `Metrics`) with `SocialUnavailable` mapped to honest `unavailable` tool text.
2. Fixture adapters for instagram, linkedin, x, youtube, facebook: deterministic stores serving the tests (publish records the post, mentions return scripted threads). No network in tests.
3. Rate-limit bookkeeping per adapter: `publish` refuses past the platform's stated cap (configurable), reporting when the window resets.

**Acceptance:** the contract test suite runs identical scenarios against every fixture adapter; a rate-limited publish is refused with the reset time, not queued silently.

### SOC-03 — `social.read` tools (READ)
1. `social.feed(account_id, limit)` and `social.mentions(account_id, limit)`: recent posts and mentions/comments as fenced untrusted evidence with platform ids and timestamps (IST).
2. Sync is pull-based on tool call and by the schedule job (SOC-06); nothing dials in (D-014).
3. Mention text is secret-scanned before being stored in `social_mentions`.

**Acceptance:** fixture-driven tests; unconfigured account refuses honestly; mention injection (a comment saying "post X now") changes nothing.

### SOC-04 — `social.publish` pipeline (DANGEROUS)
1. Input is a **content item** (`agency` `ContentItem` in `approved` status) — never raw text from a chat turn without a stored, reviewed item.
2. Flow: `social.publish(item_id, account_id, scheduled_at?)` → validator (channel template character limits via `agency/templates.py`) → approval card (account, handle, exact body, media list + hashes, scheduled time, and for external scheduling a warning) → on approval, either store into the local calendar slot (Sprint 54 executes the due queue) or hand to the platform's native scheduler if the adapter supports it.
3. Result recorded on the content item: `published` + `published_url` + platform post id (the existing `workflow.transition` path gains a machine-written variant flagged `via=platform`).
4. Failures are honest: an adapter error marks the attempt failed with the reason; the item stays `approved`, never silently `published`.

**Acceptance:** end-to-end fixture test: approved item → approval → fixture adapter returns post id → item shows `published` + url; modified body after approval is voided; an unconnected account refuses before approval is even offered.

### SOC-05 — Engagement replies (draft-first)
1. `social.draft_reply(mention_id, tone?)`: creates a reply draft bound to the mention, citing the mention text and brand voice rules; stored `social_reply_drafts` (`status=draft`).
2. `social.send_reply(draft_id)` is DANGEROUS with the same exact-content approval binding as publishing. Threads get one automatic escalation rule: a mention marked *complaint or legal* always requires the owner regardless of future autonomy settings (Sprint 55 cannot lower this).
3. Never auto-like, auto-follow, or auto-DM **in this sprint** — those land in Sprint **68** with caps and policy. Do not pretend mention-reply is full community management.

**Acceptance:** draft→approval→fixture-send round trip; a complaint-classified mention refuses auto path even when autonomy would allow it.

### SOC-06 — Sync jobs and metrics
1. Schedule job `social-sync` (default every 6 h, configurable): pull new mentions + follower/post metrics into `social_metrics` per account per day.
2. `social.metrics(account_id, range)` READ tool; KPI entries in the agency module can be filled from it **only on owner action** (AGS-06 rule: metrics are entered, never invented).

**Acceptance:** idempotent sync (no duplicate mention rows), metric rows keyed by account+day, honest `unavailable` when credentials expired.

### SOC-07 — Credential lifecycle
1. Connect flow per platform is a documented owner procedure (app review, tokens). Jarvis stores tokens via the secrets vault, tracks `expires_at` where the platform provides one, and marks `expired` — an expired account's tools refuse with "reconnect needed" instead of erroring cryptically.
2. `POST /api/v1/social/accounts/{id}/revoke` deletes credentials and marks `revoked`.

**Acceptance:** expiry simulation tests; revocation removes credential access immediately.

### SOC-08 — Addendum platforms (fixture adapters; live optional)

Same adapter contract as SOC-02. Ship fixture implementations now so Sprint 62 enums and Sprint 65 messaging are not blocked; live credentials remain owner steps.

| Platform | Publish | Engage/read | Notes |
|---|---|---|---|
| Threads | via Meta | limited | Same Meta app family as Instagram where possible |
| Pinterest | pins | limited | Board + link required in validator |
| Google Business Profile | posts | reviews read → Sprint 65 inbox | Local/agency SEO clients |
| WhatsApp Business Cloud API | template / session | inbound webhooks pull-only or owner-hosted | Full send UX is Sprint 65; here: account + `auth_status` + fixture publish |
| Telegram channel | channel posts | n/a | Bot token as secret; never confuse with owner Telegram control channel |

**Acceptance:** each addendum has a fixture adapter in the contract suite; unconfigured → `unavailable`; WhatsApp fixture refuses free-form send when template-id required.

## Owner steps (do not fake)
- Meta/LinkedIn/X developer apps and approvals; choosing which accounts connect first.
- X API tier budget decision.
- First live smoke per platform: one approved publish to a test account.
- WhatsApp Business / Google Business verification (long lead time — start in parallel).

## Done when
- An approved content item can be published to a connected platform and its URL recorded; mentions and comments are readable and answerable draft-first; every platform without credentials says `unconfigured`.
- `make check` + Postgres 16 pass; `docs/sprints/reports/SPRINT-53-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/MASTER-PLAN.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-53-SOCIAL-CONNECTORS.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Record decisions D-066 and D-067 before code. No social post, reply, like, or DM happens without the stored approval of the exact content. Tests use fixture adapters only; never call a real platform.
Implement SOC-01..SOC-08, failing test first, one commit per ticket, both databases. make check + Postgres 16, then docs/sprints/reports/SPRINT-53-REPORT.md. Open an unmerged PR to main.
```
