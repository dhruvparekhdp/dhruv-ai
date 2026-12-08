# Cursor Sprint 59 — Connector Lifecycle, Platform Risk, and Retract

**Status:** Proposed, 6 Dec 2026 · **Run order:** after Sprint 53, ideally overlapping Sprint 54  
**Depends on:** Sprint 53 (adapters, accounts), Sprint 46 (secrets vault for token storage), Sprint 55 (grants consume healthy accounts)  
**Estimate:** 7–9 engineering days + owner app-review lead time (start now — see §OWNER)  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Why it exists:** Sprint 53 connects accounts; nothing keeps them connected, retires them safely,
or retracts a published mistake. In real operation, accounts silently expiring and a wrong post
with no delete path are the two failures that cost the most trust — with clients watching.

**Record decision before coding:**

- **D-071 · Poll-first; webhooks only behind an explicit grant.** Platform webhooks need a public
  HTTPS endpoint, which inverts the "nodes dial out; nothing dials in" boundary (D-014). Sync is
  polling by default. A webhook receiver may be added later only as a hardened, separately
  authenticated endpoint with its own decision record — never as a casual convenience.

## Tickets

### TOK-01 — Token lifecycle automation
1. `social_accounts` gains `token_expires_at`, `refresh_token_secret_id`, `last_refresh_at`, `refresh_error`.
2. Schedule job `social-token-refresh` (hourly): refresh any token expiring within 72 h through the platform adapter; on failure set `auth=expired`, file an alert (Sprint 56 rules), and surface "reconnect needed" on every tool for that account.
3. Refresh runs **before** any scheduled publish that depends on the account — a publish whose account refreshed successfully 5 minutes ago does not race the expiry.
4. Refreshed tokens are stored via the secrets vault; old values are overwritten atomically; refresh failures never log response bodies (they can echo tokens).

**Acceptance:** fixture adapter with a short-TTL token: refresh succeeds, expiry is caught before publish, a failing refresh marks `expired` and blocks publishes honestly; secrets never appear in logs or trajectories.

### TOK-02 — Health rollup for accounts
1. Per-account health in `/api/v1/system` and the fleet/agency panels: `unconfigured | connected | expiring_soon (<72h) | expired | revoked | rate_limited(until)`.
2. The agency daily brief (Sprint 54) lists accounts needing attention by name.

**Acceptance:** each state is produced by a fixture scenario and rendered; `expiring_soon` appears in the brief exactly once per day per account.

### TOK-03 — Retract, edit, hide (crisis controls)
1. Adapter contract gains `retract(platform_post_id)`, `edit(platform_post_id, new_body)` (where the platform supports edit), and `hide_comment(comment_id)` (minimal hook).
2. `social.retract(item_id)` is DANGEROUS with exact-binding approval (platform, post id, reason). It marks the local content item `retracted` (new status in the workflow enum, additive) and records the platform's response.
3. **Incident drill** in `drills/`: a planted wrong publish is detected (Sprint 55's misfire detection), retracted via the drill, and the audit trail shows publish→detect→retract with timestamps.
4. The incident runbook (`docs/runbooks/SOCIAL-INCIDENT.md`): first 5 minutes (halt via `agency.halt`, retract, assess), first hour (notify affected client if a client brand, record in audit), follow-up (weekly review entry).
5. **Full community moderation** (hide/delete/report/block/strikes/DMs/ad comments) is Sprint **68** — this ticket only needs own-post retract/edit and a working `hide_comment` primitive the 68 suite reuses.

**Acceptance:** retract/edit/hide round-trip against fixture adapters; the drill passes end to end; a retracted item cannot be re-published without a fresh approval.

### TOK-04 — Platform compliance metadata
1. Each publish/reply records `ai_assisted: true` and the platform's disclosure requirement (config table `platform_policies`: per platform, disclosure label text, automation-allowed scope, and the ToS citation the owner reviewed).
2. Validation warns when a platform's policy row is missing or older than 90 days — policies drift; the system should nag rather than assume.
3. Per-platform daily action ceilings (anti-ban): enforced in `execute_with_grant` (Sprint 55) and documented per platform in `platform_policies`.

**Acceptance:** publishing without a policy row warns; ceilings block the N+1 action with the reset time; the disclosure flag is stored and visible in the audit.

### TOK-05 — Staging accounts and the live smoke ladder
1. `docs/runbooks/SOCIAL-LIVE-SMOKE.md`: per platform, the ordered ladder — read-only sync → draft (no post) → approved post to a staging/test account → first real post. Each rung is recorded with evidence before the next.
2. A `JARVIS_SOCIAL_DRYRUN=1` mode on every live adapter: the full pipeline runs and the adapter logs the exact request it *would* have made instead of making it. Dry-run never increments rate limits and never counts as a publish.

**Acceptance:** dry-run mode is proven per adapter (request logged, nothing sent); the ladder doc lists owner steps per platform.

## §OWNER — Start this week (critical path, no code)

1. **Meta:** create the developer app now; convert Instagram accounts to Business/Creator; request `instagram_content_publish`, `pages_manage_posts`, `read_comments` — app review is the long pole.
2. **LinkedIn:** register the company page; apply to the partner program for `w_member_social` scopes; assume company-page-only posting.
3. **X:** pick the API tier (read access is paid; decide the monthly budget).
4. **YouTube:** OAuth consent screen + Data API quota request.
5. Create one **staging account per platform** for the smoke ladder.

## Done when
- Accounts self-heal or scream honestly, a wrong post can be retracted in one approved action, platform policies are recorded and enforced, and dry-run mode exists on every adapter.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-59-CONNECTOR-LIFECYCLE.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Record decision D-071 before code. No webhook endpoints in this sprint. Refresh failures and retract actions must never log token material.
Implement TOK-01..TOK-05 plus the incident drill in drills/, failing test first, one commit per ticket, both databases. Open an unmerged PR to main.
```
