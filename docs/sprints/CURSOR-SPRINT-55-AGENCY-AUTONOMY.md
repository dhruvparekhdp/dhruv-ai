# Cursor Sprint 55 — Agency Autonomy: Major-Only Escalation

**Status:** Proposed, 6 Dec 2026 · **Revised:** 8 Dec 2026 (owner: run autonomously; ask only for majors)  
**Run order:** 6th of the 50-series (after 50–54; pair with Sprint 66 for brain wiring)  
**Depends on:** Sprints 50, 52, 53, 54; Sprint 40 (PCC); Telegram approvals; ideally Sprint 66 in flight  
**Estimate:** 10–14 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** Dhruv-AI **runs the agency day-to-day without waiting for input**. You are
interrupted only for **major** decisions. Routine publish, reply, triage, draft, plan, and report
loops execute under standing policy. One `/halt` always wins.

This replaces the earlier "every dial starts closed" posture with **autonomous routine + major gate**,
after a single owner enablement ceremony per brand (not per post).

## Starting point

- After 52–54: mail/social/content paths exist; default was per-item approval (interactive TTL cards).
- That model does not scale to "fully automated agency run by AI and me".
- Standing grants (below) are the mechanism that keeps CLAUDE.md intact: danger still sits at the
  tool boundary; autonomy is an audited **policy grant**, not an agent override.
- Brain integration for drafts/memory/episodes: Sprint **66**.

## Record decisions before coding

- **D-068 · Autonomy is a standing grant, not an approval skip.** (unchanged core) A grant
  authorises a *class* of pre-validated action without a per-item card. Audited, capped, revocable.
- **D-069 · The autonomy kill switch is independent.** `agency.halt` / Telegram `/halt` stops all
  scheduled agency actions immediately; survives restart.
- **D-086 · Default agency posture is autonomous-routine / major-ask.** Once the owner enables
  `agency_mode=autonomous` for a brand (ceremony below), routine classes run without pinging Dhruv.
  **Major** classes always park. There is still no silent global bypass of halt, caps, verify, or
  brand isolation. Enabling autonomy is an owner act recorded in DECISIONS/audit — agents cannot enable it.
- **D-087 · Major vs routine is a coded classifier, not a prompt vibe.** The table in AUT-01 is
  authoritative. Ambiguous items default to **major** (ask). Owner can move a subclass to routine
  only by editing policy (PCC / grants), never by chat coaxing.

## Enablement ceremony (once per brand) — [OWNER]

1. Connect required accounts (53) and confirm brand voice vault doc (54/66).
2. `POST /api/v1/agency/brands/{id}/autonomy` with `mode=autonomous`, daily caps, quiet hours,
   allowed handles, spend ceilings (ads later).
3. Seeds standing grants for all **routine** classes from AUT-01 defaults.
4. Telegram confirms: "Brand X is autonomous for routine; majors will ping you. /halt anytime."

Until ceremony: behave as today (park outbound). After ceremony: routine auto; major ask.

## Tickets

### AUT-01 — Action classes: routine vs major

| Class | Examples | Posture after enablement |
|---|---|---|
| `create_draft` | content, replies, report narratives | **Routine** — auto |
| `content_plan_apply` | accept calendar proposal within cadence | **Routine** — auto |
| `triage` | label mail/mentions, lead stage on clear signals | **Routine** — auto |
| `publish_scheduled` | post item already in `approved`/`scheduled`, within template + media hashes | **Routine** — auto |
| `reply_mention` | non-complaint, within voice + length, allowlisted handle | **Routine** — auto |
| `reply_email` | template/FAQ-class client replies | **Routine** — auto |
| `metrics_sync` | pull KPIs, write MetricEntry | **Routine** — auto |
| `nurture_step` | enrol/send **draft**; send only if mail grant allows | **Routine** for draft; send per mail class |
| `escalate_complaint` | legal, harassment, refund threat, press | **Major** — always ask |
| `voice_or_persona_change` | edit brand voice / do-not lists | **Major** |
| `spend_or_budget` | ads budget up, new campaign, bid changes | **Major** (64) |
| `contract_money` | send proposal, mark invoice paid, change retainer | **Major** (65) |
| `first_publish_to_new_channel` | first ever post on a newly connected handle | **Major** once, then routine |
| `crisis_retract` | delete/hide live post | **Major** |
| `cold_outreach_blast` | >N prospects or new sequence to cold list | **Major** |
| `autonomy_policy_change` | widen caps, add class, disable halt | **Major** — owner only |
| `client_offboarding` | erase client | **Major** |
| `portal_routine` | browser playbook reads/exports (Sprint 67) | **Routine** after enablement |
| `portal_mutate` | browser clicks that change ads/content/settings | **Major** (grantable later, low cap) |
| `portal_login` | MFA / login / captcha | **Major** — never grantable |
| `inbox_sync` / `reply_comment` / `mod_hide_spam` | Sprint 68 community | **Routine** (non-escalate labels) |
| `mod_report` / `mod_delete` | abuse report / delete | Routine denylist / else **Major** |
| `mod_block` | block user | **Major** (policy may soften after strikes) |
| `growth_follow` | follow/unfollow | **Off** — Major to enable (D-095) |

1. Schema: `standing_grants` + `agency_brand_autonomy` (`mode=manual|autonomous`, caps JSON,
   quiet_hours_ist, allowed_handles, enabled_at, enabled_by).
2. Agents may *request* grant changes; only owner API/Telegram applies them.
3. `escalate_complaint` and `autonomy_policy_change` are **not grantable**.

**Acceptance:** table-driven tests for every class; ambiguous fixture → major; enablement required
before routine executes.

### AUT-02 — Grant-aware executor + major queue

1. `execute_with_grant(action_class, brand, payload)`:
   - halt? → refuse;
   - major class? → enqueue `agency_major_queue` + Telegram card (digestable), do not execute;
   - routine + mode autonomous + grant + caps + quiet hours + verify ok? → execute + audit;
   - else → major queue or manual approval (same card UX).
2. Daily caps, consecutive-failure budget, handle allowlist unchanged from prior design.
3. Digest approvals: one Telegram card for up to N majors ("approve all routine-looking / review each").

**Acceptance:** routine path has zero owner round-trip in tests; major never auto-fires; audit complete.

### AUT-03 — Scheduled agency loop (no input required)

Hourly `agency-ops` (IST), per autonomous brand:

1. Sync mentions/mail/metrics.
2. Triage → drafts (brain context pack from Sprint 66).
3. Apply content plan for empty cadence slots → draft → auto-verify → schedule.
4. Publish due scheduled items under `publish_scheduled`.
5. Send due routine replies under reply classes.
6. File overnight summary into brief + episode (66).
7. Anything classifier marks major → queue only.

Per-run budgets; idempotent; restart-safe; one failing adapter trips failure budget for that brand.

**Acceptance:** full day simulated with fixtures, zero owner messages, majors list non-empty when
complaint planted; no double publish.

### AUT-04 — Halt, resume, misfire tripwire

1. `/halt` and `/halt <brand>` persistent; `/resume` owner-only.
2. Misfire: published body/media hash ≠ approved item → alert + auto-suspend that brand's
   `publish_scheduled` grant + force major for next publish.
3. Cap exhaustion → notify once/day, continue other classes.

**Acceptance:** halt mid-loop; misfire drill in `drills/`; resume cannot be non-owner.

### AUT-05 — Weekly autonomy review (proposes only)

1. Actions by class, major rate, edit rate on drafts, KPIs, halts, misfires.
2. Recommends cap tweaks as **proposals** (major to apply).
3. If major rate > 30% of actions, review suggests tightening classifier examples — not silent widen.

**Acceptance:** pure Python from stored rows; proposals never self-apply.

### AUT-06 — UI + Telegram

1. Agency panel: mode badge (`autonomous|manual|halted`), grants, major queue, audit, enablement CTA.
2. Major queue: approve / edit / deny; approve executes through same executor.
3. Health: `agency_autonomy: N brands autonomous`.

**Acceptance:** UI tests; real data only.

### AUT-07 — Classifier fixtures and owner policy pack

1. YAML/JSON policy pack under `agency/autonomy_policy.yaml` listing major keywords/signals
   (legal, refund, "sue", press, budget numbers over threshold, etc.).
2. Tests cover India-English and common client phrases.
3. PCC level mapping: routine ≤ L2 with grant; major ≥ L3 park (Sprint 40).

**Acceptance:** phrase table tests; threshold spend → major.

## Hard rules that do not move

- Agents never call agents; scheduler owns the loop.
- No second execution path around `execute_with_grant` for DANGEROUS platform actions.
- Grants, audits, halt, major queue are durable tables.
- Unconfigured platform → honest `unavailable`, never fake publish.
- Money, legal, crisis, policy changes: always major.
- Brain/verify/memory rules from Sprint 66 apply inside the loop.

## Owner steps

- Run enablement ceremony on one demo brand first.
- Keep Telegram reachable for majors and `/halt`.
- Start Meta/Google/WhatsApp app reviews in parallel (still the long pole).

## Done when

- Demo brand runs seven simulated days with **no routine owner input**, majors only when planted,
  halt/misfire drills green, weekly review produced, brain context pack used every draft (66 hook).

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/MASTER-PLAN.md, docs/sprints/CURSOR-SPRINT-RULES.md,
docs/sprints/CURSOR-SPRINT-55-AGENCY-AUTONOMY.md, and docs/sprints/CURSOR-SPRINT-66-BRAIN-AGENCY-UNIFIED-LOOP.md.
First report: branch, HEAD, git status. Never edit nested dhruv-ai/.
Record D-068, D-069, D-086, D-087 before code. Routine autonomous after owner enablement; majors always ask.
Implement AUT-01..AUT-07. make check + Postgres 16. Open an unmerged PR to main.
```
