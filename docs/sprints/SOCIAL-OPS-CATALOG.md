# Social & agency ops catalog — every small thing

**Status:** 8 Dec 2026 · **Purpose:** Exhaustive checklist so Agency Studio does not ship "post + reply" and call community management done.  
**Maps to:** Sprint 53 (core publish), **68** (community/moderation/DMs), 58 (formats/media), 59 (edit/hide/delete post), 55 (routine vs major), 64 (ads + **ad comments**), 67 (UI fallback).

Legend: **Have plan** = ticket exists · **Gap → 68** = was missing, now Sprint 68 · **Major** = always ask owner · **Routine** = auto after brand enablement · **API?** = often partial; browser playbook if needed.

---

## 1. Publishing & post lifecycle

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Feed post (image/text/link) | ContentItem → publish | 53 | Routine if scheduled+verified |
| Carousel / multi-image | media_asset_ids ordered | 58+53 | Routine |
| Reel / Short / TikTok video | upload + cover + captions | 58+53 | Routine |
| Story (24h) | separate template + expiry | **68** | Routine |
| First comment under own post | SEO/CTA comment | **68** | Routine |
| Cross-post / atomize per channel | per-platform body variants | 54 plan + **68** | Routine |
| Schedule / reschedule / cancel slot | calendar | 54/62 | Routine |
| Edit live caption | platform edit API | 59 | Major if meaning changes; else Routine |
| Hide / unhide / delete own post | crisis path | 59 | **Major** (`crisis_retract`) |
| Pin / unpin post | | **68** | Routine |
| Boost / promote organic post | spend | 64 | **Major** (`spend_or_budget`) |
| Collaborator / duet / stitch tags | where API allows | **68** | Routine |
| Location / product tags | IG shopping etc. | **68** | Routine |
| Alt text / captions / SRT | a11y | 58+**68** | Routine |
| AI disclosure flag | platform policy | 59 | Routine metadata |
| Verify published OK (render check) | screenshot or API get | 53+67 | Routine; fail → alert |

## 2. Inbox: comments, mentions, tags, ad comments

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Sync comments on own posts | not only @mentions | **68** (53 only mentions) | Routine sync |
| Sync replies / nested threads | | **68** | Routine |
| Sync story replies | | **68** | Routine |
| Sync tags / UGC tagged posts | | **68** | Routine |
| Sync **ad comments** | often forgotten | **68**+64 | Routine |
| Classify: spam / FAQ / praise / complaint / legal / crisis | coded+model assist | **68** | Routine classify |
| Reply to comment | draft→send | 53 mention path generalized in **68** | Routine non-complaint |
| Reply privately (move to DM) | | **68** | Routine FAQ; Major complaint |
| Like / react to comment | | **68** | Routine (cap) |
| Ask question / poll stickers follow-up | | **68** | Routine |
| Saved replies / macros from vault FAQ | | **68** | Routine |
| Response SLA clock + breach alert | per brand policy | **68** | Routine alert |
| Sentiment / theme rollup | weekly | 64/68 | Routine |

## 3. Moderation (the “small things” you named)

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Hide comment | author may still see | **68** | Routine for spam policy hit |
| Unhide comment | | **68** | Routine |
| Delete comment | | **68** | Routine spam; Major if borderline |
| Restrict / limit user | Meta restrict | **68** | Routine after N strikes |
| Block user | | **68** | **Major** first time per user; then Routine if policy says |
| Unblock | | **68** | Major |
| **Report abuse to platform** | harassment, scams, IP | **68** | Routine for clear spam/scam patterns; Major for gray |
| Approve / reject pending comments | filtered folders | **68** | Routine per keyword policy |
| Keyword / regex spam filters | per brand | **68** | config = Major to edit |
| Link/scam denylist | | **68** | Routine enforce |
| Profanity / hate lists (locale: en/hi) | | **68** | Routine |
| Screenshot before delete | evidence | **68** | Routine |
| Moderation audit log | who/what/why | **68** | always |

### Strikes (three meanings — all covered)

| Kind | Meaning | Plan |
|---|---|---|
| **Commenter strikes** | Agency-side: warn → restrict → block after N violations | **68** `social_actor_strikes` |
| **Brand platform strikes** | Meta/YouTube/X policy strikes *against the client account* | **68** monitor + major alert; never “clear strike” via bot |
| **Internal staff/process strikes** | Misfire / wrong publish suspends grants | 55 misfire tripwire |

## 4. Direct messages & message requests

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Sync DM inbox + requests | IG/FB/X where API allows | **68** (53 explicitly skipped) | Routine sync |
| Accept / decline message request | | **68** | Routine accept if policy; else Major |
| Reply DM | | **68**/65 WhatsApp | Routine FAQ; Major sales/legal |
| Send media in DM | | **68** | Major unless template |
| Label DM (support/lead/spam) | CRM link to Lead | 63+**68** | Routine |
| Hand off to client portal / email | | 65 | Routine notify |

## 5. Community growth & light engagement (capped)

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Like others’ posts (allowlisted accounts only) | anti-ban caps | **68** | Routine tiny cap or off by default |
| Follow / unfollow | high ban risk | **68** | **Off by default**; Major to enable |
| Repost / share / quote | | **68** | Routine if content approved |
| Contest / giveaway entry rules enforce | | **68** | policy Major to set |
| UGC rights request template | | **68** | Routine send; store grant |

## 6. Listening & reputation (beyond owned inbox)

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Brand keyword alerts | web/news + social search where API | 08 world + **68** light | Routine alert |
| Competitor post notes | | 63 watch | Routine research note |
| Review sites (GMB etc.) | | 65 | see 65 |
| Crisis spike detector | volume/sentiment | **68** | Major card + pause publish option |

## 7. Ads-adjacent organic ops

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Moderate comments under ads | | **68** | same as organic |
| Pause organic schedule when crisis | | 55+**68** | Major or auto-pause if policy |
| Creative fatigue flag | | 64 | Routine advisory |

## 8. Reporting to client (ops, not vanity)

| Action | Notes | Plan | Autonomy |
|---|---|---|---|
| Daily: published OK, unanswered, SLA breaches | | 54 brief + **68** | Routine |
| Weekly: top/worst posts, mod actions, strikes | | 64 narrative + **68** | Routine draft |
| Monthly client pack | KPIs vs baseline | 64/65 | Routine draft; send Major or grant |
| Moderation log export | | **68** | Routine |

## 9. Onboarding / access (agency setup basics)

| Action | Notes | Plan |
|---|---|---|
| Role-based access (Business Manager), not shared passwords | checklist | 54/62/61 |
| Moderation policy signed with client | vault doc | **68** |
| FAQ / saved replies pack | vault | **68**+66 |
| Quiet hours / SLA / languages | brand settings | 62+**68** |
| Escalation matrix (copy of industry standard) | coded | **68** + 55 majors |
| Offboarding: revoke roles + wipe profiles | | 61+67 |

---

## Coverage summary (why it felt incomplete)

| Area | Before this catalog | After |
|---|---|---|
| Publish feed item + mention reply | Sprint 53 | kept |
| Stories, first comment, pin, carousels detail | thin / media only | **68** + 58 |
| Full comment inbox + ad comments | **missing** (53 = mentions only) | **68** |
| Hide/delete/report abuse/block | **missing** (59 = own post retract only) | **68** |
| DMs | explicitly out of 53 | **68** |
| Likes/reacts | explicitly forbidden in 53 | **68** capped |
| Commenter strikes + brand strike alerts | **missing** | **68** |
| Moderation policy + SLA + macros | **missing** | **68** |
| Crisis pause + spike | partial 55 | **68** |

**Default:** unclassified or gray-area moderation → **Major**. Clear spam/scam matching brand denylist → **Routine**. Legal/hate/self-harm → **Major** + never public speculative reply.
