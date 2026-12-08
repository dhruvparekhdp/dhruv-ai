# Cursor Sprint 68 — Community Management, Moderation & Full Inbox

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 53 (accounts + publish + mention reply); overlaps 55/59/64  
**Depends on:** Sprint 53, Sprint 54 (brand voice), Sprint 55 (routine/major), Sprint 59 (own-post retract — complementary), Sprint 46 secrets  
**Estimate:** 14–18 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Catalog:** [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md) — this sprint closes the “small things” gap: comments, DMs, hide/delete, report abuse, strikes, stories, first comments, SLAs, macros, crisis pause.

## Why

Sprint 53 ships connect + feed publish + **mention** reply and explicitly defers likes, DMs, and broad moderation. Real agency social ops is mostly inbox and moderation. Without this sprint, “fully automatic agency” cannot handle a spam flood, a nasty comment, a DM lead, or an ad-comment complaint.

## Record decisions before coding

- **D-092 · Owned-inbox actions are first-class adapter methods.** Extend `app/social` beyond `publish`/`mentions` with: `list_comments`, `reply_comment`, `hide_comment`, `delete_comment`, `like_comment`, `list_dms`, `send_dm`, `report_content`, `block_user`, `restrict_user`, `pin_post`, `publish_story`, `publish_first_comment` — each returning honest `unsupported` per platform rather than faking.
- **D-093 · Moderation policy is data, not prompt prose.** Per brand: keyword lists, strike thresholds, SLA hours, saved-reply ids, escalate-always labels. Changing policy is **major**; enforcing it is routine.
- **D-094 · Report-abuse and block are audited evidence actions.** Before delete/report/block, store screenshot or raw payload hash + reason code. Gray-area reports are major; denylist-exact spam may be routine.
- **D-095 · Follow/unfollow stays off by default.** Enabling growth automation is an owner major with hard daily caps; many platforms ban this pattern.

## Tickets

### CM-01 — Expand adapter contract + fixtures

1. Widen `app/social/base.py` with the D-092 methods; each platform fixture implements what it can and returns `unsupported` otherwise.
2. Capability matrix table in code + docs: platform × action → `yes|limited|unsupported|browser_playbook`.
3. Rate limits per action class (reply, hide, dm, like).

**Acceptance:** contract suite calls every method on every fixture; unsupported is explicit string, never empty success.

### CM-02 — Unified engagement inbox

1. Tables: `social_engagements` (id, brand_id, account_id, kind=`comment|reply|mention|tag|story_reply|ad_comment|dm|message_request`, platform_ids, parent_id, body, author_handle, author_external_id, sentiment_hint, labels JSON, status=`new|triaged|replied|hidden|deleted|escalated|ignored`, sla_due_at, synced_at).
2. Sync job extends `social-sync`: pull comments on recent posts **and** ad comments when ads account linked (64); DMs when scoped.
3. Tools: `social.inbox(brand_id, filters)`, `social.thread(engagement_id)`.
4. UI (62 Community tab): filters, SLA red/yellow, open thread.

**Acceptance:** fixture post with 3 comments + 1 ad comment + 1 DM all appear; brand isolation; injection text cannot trigger tools.

### CM-03 — Classify + SLA + escalation matrix

1. Deterministic classifier pipeline (keywords → labels) then optional model assist for gray; labels: `spam|scam|faq|praise|complaint|legal|hate|crisis_spike|lead|other`.
2. Brand `moderation_policy` JSON/vault: escalate_always, hide_words, delete_words, languages, business_hours_ist, sla_minutes by label.
3. Auto: spam/scam matching delete/hide lists → enqueue routine mod action; legal/hate/complaint → major queue with draft holding reply only if policy allows.
4. SLA breach → alert + brief line.

**Acceptance:** table-driven phrase tests (en+hi samples); ambiguous → major; hours wrapping midnight.

### CM-04 — Reply / like / first-comment / macros

1. Generalize 53 reply path to any engagement: `social.draft_reply(engagement_id)` uses brand voice + **saved macros** from vault (`agency/macros/*.md` or Template kind).
2. `social.send_reply` under grant `reply_mention` / new `reply_comment` / `reply_dm`.
3. `social.react(engagement_id, reaction)` capped routine.
4. `social.first_comment(content_item_id, body)` posts CTA comment after publish success.
5. Private reply / “continue in DM” when policy says.

**Acceptance:** macro substitution safe (no other brand data); complaint still major; first_comment bound to published item.

### CM-05 — Moderation actions: hide, delete, restrict, block, report

1. Tools/playbooks: `social.hide`, `social.unhide`, `social.delete_engagement`, `social.restrict_author`, `social.block_author`, `social.report_abuse(reason_code, notes)`.
2. Evidence: artefact screenshot or API payload snapshot before mutate (D-094).
3. Grant classes: `mod_hide_spam` (routine), `mod_delete` (routine for denylist else major), `mod_report` (routine scam patterns / major else), `mod_block` (major first; policy may allow routine after strikes).
4. Browser playbook fallback (67) when API `unsupported`.

**Acceptance:** every action audited; gray report parks; denylist hit auto-hides in autonomous mode.

### CM-06 — Strikes (commenter + brand account)

1. `social_actor_strikes`: brand_id, author_external_id, platform, count, last_reason, status=`clear|warned|restricted|blocked`.
2. Policy: e.g. hide+warn at 1, restrict at 2, major for block at 3 (configurable).
3. `platform_account_striikes` or alerts: when adapter/metrics expose account restriction / strike / shadowban signals → **always major** Telegram; do not auto-appeal.
4. Weekly report section: strikes issued, blocks, reports filed.

**Acceptance:** strike progression fixture; brand platform strike never auto-cleared.

### CM-07 — DMs and message requests

1. Sync + list message requests; `social.accept_request` / `decline` per policy.
2. DM send path same hash-binding as mail; templates for IG where required.
3. Label → optional Lead creation (63) for `lead` class.
4. WhatsApp remains 65 but shows in same inbox UI via kind=`dm` provider=`whatsapp`.

**Acceptance:** unconfigured DM scope → unavailable; lead creation idempotent; no auto-DM blast (cold blast stays major).

### CM-08 — Stories, pin, share/quote, UGC rights

1. Story publish from ContentItem format=`story` (validators 58).
2. `social.pin_post` / `unpin`.
3. `social.share_or_quote` only of allowlisted or owned content ids.
4. UGC: detect tag → draft rights-request macro → on grant store `ugc_rights` row.

**Acceptance:** story expiry recorded; pin audited; UGC without rights never republished.

### CM-09 — Crisis controls

1. Spike detector: N negative labeled engagements / hour → major card + optional **auto-pause** scheduled publishes for brand (policy flag).
2. One-click `/halt brand` already in 55; CM adds “pause organic only”.
3. Crisis checklist artefact: screenshot thread, stop boosts (64 major), draft holding statement.

**Acceptance:** planted spike pauses schedule when policy on; does not delete posts automatically.

### CM-10 — Growth actions (default off)

1. `social.like_external` / `follow` behind feature flag + allowlist handles + daily cap ≤ 10.
2. Enabling flag = major; D-095.
3. Tests prove default refuse.

**Acceptance:** default config fails follow; enabled config respects cap.

### CM-11 — Daily community brief + eval cases

1. Extend agency brief: inbox counts, SLA breaches, mods last 24h, strikes, DMs waiting, ad-comment backlog.
2. 15 eval cases from catalog (spam hide, legal escalate, DM lead, first comment, report abuse, strike ladder, crisis pause, unsupported platform honesty, cross-brand leak, macro FAQ).

**Acceptance:** Sprint 11 schema; offline green.

## Autonomy class additions (merge into Sprint 55 table)

| Class | Default |
|---|---|
| `inbox_sync` | Routine |
| `reply_comment` | Routine if non-escalate label |
| `reply_dm` | Routine FAQ macro only |
| `mod_hide_spam` | Routine |
| `mod_delete` | Routine denylist / else Major |
| `mod_report` | Routine scam pattern / else Major |
| `mod_block` | Major (policy may soften after strikes) |
| `react_like` | Routine capped |
| `story_publish` | Routine if scheduled item |
| `growth_follow` | Off / Major to enable |

## Out of scope

- Buying engagement, pods, fake followers.
- Auto-appealing platform strikes against the brand.
- Full social listening firehose (light alerts only; paid listening later).

## Done when

- Catalog sections 2–5 and strikes have fixture-proven tools and autonomy wiring.
- Ad comments and DMs appear in one inbox.
- Report abuse + hide/delete + strike ladder audited.
- Marketing agent can run community loop without free-form `browser.act`.

## Kickoff prompt

```
Implement Cursor Sprint 68 per docs/sprints/CURSOR-SPRINT-68-COMMUNITY-MODERATION-AND-INBOX.md,
SOCIAL-OPS-CATALOG.md, and CURSOR-SPRINT-RULES.md.
Record D-092–D-095 first. Expand social adapters; unsupported ≠ success.
Gray moderation = major. Tests fixture-only. Open an unmerged PR to main.
```
