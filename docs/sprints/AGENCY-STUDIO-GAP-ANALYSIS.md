# Agency Studio — gap analysis vs a fully automated AI+owner agency

**Status:** 8 Dec 2026 · **Audience:** planning (feeds Sprints 53–55, 58–61, and **62–65**)  
**Verdict:** the **data layer is complete**; the **operating layer is almost absent**. Social is
names and checklists only. The PWA Agency page exposes three thin forms. Nothing posts, replies,
buys ads, invoices, or reports to a client. That matches the user's instinct: "less fields and
almost no social media integration."

## What is already true in the repo (verified)

| Layer | State | Evidence |
|---|---|---|
| Domain models | **28/28 entities** have store + router + brand isolation | `agency/models.py`, `app/agency_gaps.gaps()` empty, PR #40 agency closeout, Sprint 32 AGS tickets |
| Content workflow | draft → review → approved → scheduled → **manual** `published` mark | `agency/workflow.py` — `published` stores a URL; does not call a network |
| Channels / access | Enums name LinkedIn, Instagram, X, YouTube, Facebook, TikTok, Meta Ads, GA, email… | `ChannelKind`, `AccessPlatform` — **labels only**; `granted` ≠ credential |
| Social connectors | **None** | no `app/social/`, no OAuth, no publish adapter |
| Agency tools / marketing agent | **None** | no `app/tools/cloud/agency.py`; SKILLS-CATALOG: "module exists, no agent reaches it" |
| Agency UI | Brands + clients + content drafts only | `app/static/index.html` agency section; creates name/website/title/body — ignores most APIs |
| Planned ops path | Sprints **53–55, 58–61** proposed 6 Dec 2026 | connectors → ops → autonomy; media; lifecycle; deliverability; client trust |

### Field thinness (why it feels empty)

Backend entities exist, but many carry only identity + status + notes. Typical CRM/agency
systems also carry industry, billing currency, retainer, SLA, timezone, ICP tags, UTM source,
pipeline probability, creative brief structure, asset links, performance targets, and
client-facing visibility. Examples today:

- **Client:** `name`, `status`, `website`, `notes` — no industry, retainer, billing contact, timezone, ICP, contract dates.
- **Channel:** `name`, `kind`, `handle`, `notes` — no `account_id`, follower count, posting cadence, OAuth status, timezone.
- **ContentItem:** title/body/status/schedule/url — no media asset ids, hashtags, CTA, UTM, AI-disclosure flag, platform post id, A/B variant group.
- **Campaign:** name/status/objective/dates/notes — no budget, channel mix, KPI targets, funnel stage.
- **KPI / MetricEntry:** exist in store — no connectors pull numbers; no client report narrative.

UI amplifies the thinness: only brand create (name+kind), client create (name+website), content
create (title+body). Leads, projects, calendar, campaigns, estimates, KPIs, competitors,
approvals, access checklist — all API-backed, **invisible in the PWA**.

## Target: one roof, autonomous routine, major-only asks, one brain

Operating model (sell → onboard → deliver → publish → engage → report → retain → improve margin),
mapped onto Jarvis departments. **Default after enablement:** the loop runs with **no daily input**.
You are pinged only for **majors** (spend, legal, voice change, crisis, contracts, first-on-channel).
Routine publish/reply/triage/draft/plan/metrics use standing grants (D-086). `/halt` always wins.

**Same mind:** agency turns use chat's context assembler, memory, vault, verify, episodes, and deep
escalate (Sprint **66** / D-084–D-085) — not a bolted-on second brain.

```
Owner (Dhruv)                     Jarvis (one brain + Agency Studio)
─────────────                     ──────────────────────────────────
Enable autonomy once / brand      marketing · analyst · operator
Majors + MFA + /halt              routine loop: draft→verify→schedule→publish
Client relationships              memory · vault · episodes · brand voice
                                  mail · social · ads · media · reports
                                  sandbox browser playbooks (when no API)
```

Industry stack layers (2026 agency OS research) and where Jarvis absorbs them:

| Agency layer | Typical tools | Jarvis home |
|---|---|---|
| CRM / sales lifecycle | HubSpot | Leads, contacts, nurture (Sprint **63**) |
| Delivery / PM | ClickUp | Projects, tasks, deliverables (already modeled; UI + tools in **62**, **54**) |
| Social publish & engage | Sprout / Buffer | Sprint **53** + **59** |
| Creative / design | Canva / Figma | Sprint **58** media + brand kit |
| Paid media | Meta / Google Ads managers | Sprint **64** (propose-only changes) |
| Analytics & client reporting | AgencyAnalytics / Looker | Sprint **64** + **65** portal |
| Profitability | Productive | Sprint **65** retainers, time, invoices |
| Client messaging | Slack / WhatsApp | Sprint **65** (WhatsApp Business + Telegram client threads) |
| Trust / isolation | — | Sprint **61** |
| Autonomy at scale | — | Sprint **55** |
| Browser portal control (UI-only sites) | Sprint 09 anonymous browser | Sprint **67** persistent brand profiles + playbooks |

## Gap matrix (build vs planned vs still missing)

| Capability | Today | Already planned | Still missing → new sprint |
|---|---|---|---|
| CRM entities CRUD | stores yes / UI no | 54 tools | **62** operator UI + schema depth |
| Social publish/reply | metadata only | **53**, **59** | Threads, WhatsApp, Google Business, Pinterest adapters in **53** addendum / **62** |
| Media / creative | none | **58** | — |
| Brand voice & drafts | none | **54** | — |
| Standing grants / halt | none | **55** (revised: autonomous routine / major-ask) | — |
| Brain↔agency unified loop | none | — | **66** assembler, memory write-back, episodes, brief |
| Major-only escalation policy | n/a (everything parked) | **55** D-086/D-087 | — |
| In-build browser for portals | Sprint 09 planned (anonymous) | — | **67** persistent profiles, playbooks, MFA handoff |
| Comments, DMs, hide/delete, report abuse, strikes, stories | 53 mentions+publish only | — | **68** + [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md) |
| Lead scoring, forms, nurture | Lead row only | — | **63** |
| Proposals → estimate → SOW | Estimate exists | — | **63** |
| Ads read + change *proposals* | AccessPlatform names ads | — | **64** |
| Metrics pull (GA4, ads, social) | MetricEntry empty | partial via 53 metrics | **64** aggregation + narrative |
| Client portal / share links | none | — | **65** |
| Invoices / retainers / time | none | — | **65** |
| Review management (GMB/App) | none | — | **65** |
| SEO rank / site audit loop | none | knowledge packs only | **64** light SEO watch |
| Competitor watch automation | Competitor row | — | **63** scheduled research notes |
| Agency brief / weekly pack | none | **54** AGY brief | — |

## Non-negotiables (do not design around)

1. **Routine outbound runs under standing grants after owner enablement** (D-068, D-086). Majors always park. No agent can enable autonomy or skip halt.
2. **Spend / legal / crisis / contracts / voice changes = always major** (D-087 table).
3. **Unconfigured platform → honest `unavailable`**, never a simulated success.
4. **Brand isolation** is a product (Sprint 61), not only a SQL WHERE clause.
5. **One brain** — agency uses assembler, memory, vault, verify (Sprint 66); no shadow context path.
6. **LinkedIn personal posting** remains effectively unobtainable — company pages only.
7. **Meta / Google / WhatsApp app review** starts **now** (Blind spot #1).
8. **India DPDP** covers client PII in CRM/mail lists.

## Recommended run order (agency-complete path)

```
56 ops gate (parallel)
50 → 51 → 52 → 53 → 58 → 59
              ↘ 54 → 66 (brain↔agency) → 61 → 55 (autonomous routine)
52 → 60
54 → 62 (operator UI + schema) → 63 (CRM/sales)
53+58 → 64 (ads + analytics) → 65 (portal + billing + messaging)
09 (sandbox browser) → 67 (agency portal profiles + playbooks)  # can overlap 64/65
53 → 68 (full community/moderation/inbox)  # can overlap 55/59
55+68+66 → 69 (QA/remaining) → 70 (golden e2e)
```

Sprints **55 + 62–70** make the agency a self-driving OS under one brain — APIs first, sandbox
browser when needed, full social inbox/moderation, QA gates, and **proven e2e sims** — with you
in the loop only for majors / MFA.

- Ops checklist: [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md)
- Build + test matrices + miss-audit: [`AGENCY-AUTOMATION-SPRINT-PLAN.md`](AGENCY-AUTOMATION-SPRINT-PLAN.md)
