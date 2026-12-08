# Agency automation — master sprint plan & test matrix

**Status:** 8 Dec 2026 · **Owner goal:** fully automatic agency (routine no input; majors only) under one brain, with complete social ops.  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Catalogs:** [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md) · [`AGENCY-STUDIO-GAP-ANALYSIS.md`](AGENCY-STUDIO-GAP-ANALYSIS.md)

This document is the **ordered build + test plan**. Individual sprint files keep ticket detail; here we lock **dependencies, Definition of Done, and unit → e2e cases** so nothing ships as “API exists” without proof.

---

## 0. Operating posture (non-negotiable in every test)

| Rule | Test implication |
|---|---|
| Autonomous routine / major-ask (D-086) | E2E day sim with **zero owner messages** for routine; planted major must ping |
| One brain (D-084) | Drafts fail if context pack skipped; cross-brand memory leak tests |
| API-first, browser fallback (D-088–090) | Preference-order tests; no Chromium on master |
| Unconfigured → `unavailable` | Never fabricate metrics/posts |
| Dual-dialect | Every storage ticket: SQLite + Postgres 16 |
| No network in CI | Fixture adapters, local fixture HTTP, scripted engines |

**Test layers (every sprint below uses these names):**

| Layer | What | Where |
|---|---|---|
| **U** Unit | Pure functions, classifiers, validators, money/cents, grant math | `tests/unit/` or colocated |
| **I** Integration | Store + router + tool boundary, both DBs | `tests/test_*.py` |
| **C** Contract | Same scenarios across all platform/fixture adapters | `tests/social/contract/` |
| **E** E2E / mission | Scripted engine + fixture platforms → full mission or hourly loop | `tests/e2e/agency/` |
| **P** Playwright UI | Operator/portal pages | `tests/ui/` |
| **D** Drill | Planted failure (misfire, spike, expired token) | `drills/` |
| **L** Live smoke | **[OWNER]** real platform; never required for merge | sprint report checklist |

---

## 1. Dependency graph (run order)

```
56 ops gate ─────────────────────────────────────────┐
50 brain ─► 51 vault ─► 52 mail ─► 53 social ─┬─► 58 media
                      │                      ├─► 59 lifecycle
                      │                      ├─► 68 community  ◄── you are here for “small things”
                      │                      └─► 67 browser portals ◄── 09 sandbox browser
                      └──────────────────────► 54 ops ─► 66 brain↔agency ─► 61 trust ─► 55 autonomy
60 deliverability ◄── 52
62 UI/schema ◄── 32/54
63 CRM ◄── 62, 54, 52
64 ads/analytics ◄── 53, 58, 54
65 portal/billing ◄── 61, 62, 64
69 agency QA & remaining ops ◄── 55, 64, 68   (NEW — misses closed here)
70 agency e2e harness ◄── 55+68+66           (NEW — golden day/week sims)
```

**Parallelism:** 56 ∥ 50; 58/59/68 after 53; 67 after 09+53; 62 after data layer; 63–65 after 54/61; 69–70 last.

---

## 2. Wave schedule

| Wave | Sprints | Outcome |
|---|---|---|
| **W0** Foundation | 56, 50, 51, 52, 09 | Brain, mail, sandbox browser, durable host |
| **W1** Social core | 53, 58, 59 | Publish media-rich posts; retract/edit |
| **W2** Operate | 54, 66, 62 | Marketing agent, brain wiring, operator UI |
| **W3** Community | 68 | Inbox, moderation, DMs, strikes, stories |
| **W4** Autonomy | 61, 55 | Trust + major-only autonomous loop |
| **W5** Growth surfaces | 63, 64, 65, 60, 67 | CRM, ads, portal/billing, deliverability, UI portals |
| **W6** Harden | **69**, **70** | Remaining SOPs + golden e2e harness |

---

## 3. Per-sprint test matrices

### Sprint 50 — Brain core
| ID | Layer | Case |
|---|---|---|
| 50-U1 | U | Assembler merges deps without global buffer growth |
| 50-U2 | U | Verify strips unsupported numeric claim |
| 50-I1 | I | Memory v2 category/dispute round-trip both DBs |
| 50-E1 | E | Chat answer cites sources; deep escalate once then stop |
| 50-N1 | I | Deep model unconfigured → honest refuse |

### Sprint 51 — Vault
| ID | Layer | Case |
|---|---|---|
| 51-U1 | U | Path jail refuses `../` |
| 51-I1 | I | FTS+vector RRF returns fixture doc |
| 51-E1 | E | Brand voice doc retrieved for draft mission |
| 51-N1 | I | Secret-shaped file refused on ingest |

### Sprint 52 — Mail/calendar
| ID | Layer | Case |
|---|---|---|
| 52-I1 | I | IMAP search fixture; send parks without approval |
| 52-E1 | E | Approved send hits fixture SMTP exactly once |
| 52-N1 | I | Another brand mailbox inaccessible |

### Sprint 09 — Sandbox browser (anon)
| ID | Layer | Case |
|---|---|---|
| 09-C1 | C | `browser.read` on fixture site |
| 09-N1 | I | No BROWSER node → refuse (not local fallback) |
| 09-N2 | I | `browser.act` parks; private IP blocked |

### Sprint 53 — Social connectors
| ID | Layer | Case |
|---|---|---|
| 53-C1 | C | publish/feed/mentions on every fixture adapter |
| 53-U1 | U | Char-limit validator per platform |
| 53-I1 | I | Account CRUD + brand isolation; secret never in JSON |
| 53-E1 | E | approved ContentItem → publish → platform_post_id + url |
| 53-E2 | E | mention → draft_reply → send_reply |
| 53-N1 | I | Body changed after approval → void |
| 53-N2 | I | Unconfigured → `unavailable` |
| 53-N3 | I | Rate limit refuse with reset time |
| 53-N4 | E | Complaint mention never auto even if grant present |
| 53-L1 | L | [OWNER] one live post to test account |

### Sprint 58 — Media
| ID | Layer | Case |
|---|---|---|
| 58-U1 | U | Aspect render specs IG/LinkedIn/X/YT |
| 58-I1 | I | Upload dedupe by sha256; traversal refused |
| 58-E1 | E | Draft media proposal → approve → fixture generate → asset |
| 58-N1 | I | No Gemini key → unavailable, no stub image |

### Sprint 59 — Connector lifecycle
| ID | Layer | Case |
|---|---|---|
| 59-I1 | I | Token expiry → tools say reconnect |
| 59-E1 | E | retract/edit/hide own post fixture |
| 59-D1 | D | Misfire → retract drill |
| 59-N1 | I | Refresh failure never logs token |

### Sprint 54 — Agency operations
| ID | Layer | Case |
|---|---|---|
| 54-I1 | I | Agency tools refuse foreign brand_id |
| 54-E1 | E | Planner routes content brief to `marketing` |
| 54-E2 | E | content.draft cites voice + examples; verify runs |
| 54-E3 | E | content.plan respects cadence; manual mode no write |
| 54-N1 | I | Marketing allowlist has no publish/send |
| 54-E4 | E | Quote mail totals == Estimate lines (server-side) |

### Sprint 66 — Brain ↔ agency
| ID | Layer | Case |
|---|---|---|
| 66-U1 | U | Context pack omits other brand episodes |
| 66-E1 | E | Draft without pack call fails runner guard |
| 66-E2 | E | Publish enqueues memory candidate with provenance |
| 66-I1 | I | Erase brand removes candidates + vault subtree |
| 66-E3 | E | “What shipped for brand X?” answers from episodes |

### Sprint 62 — Operator UI + schema
| ID | Layer | Case |
|---|---|---|
| 62-I1 | I | New columns nullable; old rows load both DBs |
| 62-P1 | P | Brand switch loads clients/content/calendar |
| 62-P2 | P | Create lead + move content to review |
| 62-N1 | P | Cannot mark social “live connected” without account_id |

### Sprint 68 — Community / moderation / inbox
| ID | Layer | Case |
|---|---|---|
| 68-C1 | C | list_comments/hide/delete/report/dm on fixtures |
| 68-U1 | U | Classifier: spam/scam/faq/complaint/legal/hate (en+hi) |
| 68-U2 | U | SLA due_at across IST quiet hours |
| 68-U3 | U | Strike ladder 1→2→3 |
| 68-I1 | I | Inbox merges comments + ad_comments + DMs |
| 68-E1 | E | Spam denylist → auto-hide under autonomy |
| 68-E2 | E | Legal comment → major queue only |
| 68-E3 | E | Report abuse stores evidence hash |
| 68-E4 | E | First comment after publish |
| 68-E5 | E | Story publish + expiry |
| 68-E6 | E | DM → label lead → Lead row |
| 68-D1 | D | Crisis spike → pause schedule |
| 68-N1 | I | Follow refused when growth flag off |
| 68-N2 | I | Unsupported action → `unsupported` not success |
| 68-P1 | P | Community tab filters + SLA colours |

### Sprint 61 — Client trust
| ID | Layer | Case |
|---|---|---|
| 61-E1 | E | Cross-brand fuzz finds zero leaks (tools+drafts) |
| 61-I1 | I | Per-brand key: revoke A cannot read B secrets |
| 61-E2 | E | Offboarding deletes portal tokens + social creds |

### Sprint 55 — Autonomy
| ID | Layer | Case |
|---|---|---|
| 55-U1 | U | Major vs routine table exhaustive |
| 55-U2 | U | Cap/quiet-hours math |
| 55-E1 | E | **Full autonomous day**, 0 owner msgs, ≥1 publish+reply+triage |
| 55-E2 | E | Planted major → Telegram/queue, not execute |
| 55-D1 | D | Halt mid-loop; misfire suspends publish grant |
| 55-N1 | I | Agent cannot create grant / enable mode |
| 55-P1 | P | Mode badge + major queue approve/deny |

### Sprint 63 — CRM / sales
| ID | Layer | Case |
|---|---|---|
| 63-U1 | U | Lead score deterministic |
| 63-I1 | I | Public form rate-limit + honeypot |
| 63-E1 | E | Nurture creates drafts only (no SMTP) |
| 63-E2 | E | Accept proposal → project + access checklist |
| 63-N1 | I | Webhook secret never echoed |

### Sprint 64 — Ads / analytics
| ID | Layer | Case |
|---|---|---|
| 64-C1 | C | Fixture ads list/metrics/propose |
| 64-E1 | E | apply_proposal without approval refused |
| 64-E2 | E | Report narrative cannot invent KPI absent from MetricEntry |
| 64-I1 | I | Daily metrics job idempotent; partial source failure OK |
| 64-N1 | I | Unconfigured GA → unavailable section not zeros |

### Sprint 65 — Portal / messaging / billing
| ID | Layer | Case |
|---|---|---|
| 65-I1 | I | Portal token cannot hit `/api/agency` |
| 65-P1 | P | Guest approves content; internal draft invisible |
| 65-E1 | E | Invoice draft cents+currency; agent cannot mark paid |
| 65-U1 | U | Profitability partial snapshot names gaps |
| 65-N1 | I | WhatsApp send without opt-in refused |

### Sprint 60 — Email deliverability
| ID | Layer | Case |
|---|---|---|
| 60-U1 | U | Bounce → suppression |
| 60-I1 | I | Cap halving on complaint rate |
| 60-N1 | E | Cold blast over threshold → major |

### Sprint 67 — Browser portals
| ID | Layer | Case |
|---|---|---|
| 67-N1 | I | Master refuses local Chromium |
| 67-C1 | C | Playbook vs local HTML fixture |
| 67-E1 | E | API connected → skip UI playbook |
| 67-E2 | E | MFA page → needs_human |
| 67-D1 | D | Wrong-click playbook suspends portal_routine |
| 67-N2 | I | Host allowlist blocks evil redirect |

---

## 4. NEW Sprint 69 — Agency QA, SOPs & remaining ops

**Why:** Miss-audit (below) found operational basics not owned by 53–68.  
**Depends on:** 55, 64, 68, 65 (billing hooks). **Estimate:** 8–11 days.  
**Doc:** [`CURSOR-SPRINT-69-AGENCY-QA-AND-REMAINING-OPS.md`](CURSOR-SPRINT-69-AGENCY-QA-AND-REMAINING-OPS.md)

Closes: publish QA gate, UTM/link check, revision/rework metrics, change-order/out-of-scope, recirculation, A/B post experiments, best-time hints, archive/export pack, QBR template, collections nudges, vertical disclaimer library, algorithm-change log, time-to-verified-access KPI.

### Sprint 69 test matrix (summary)
| ID | Layer | Case |
|---|---|---|
| 69-U1 | U | Link/UTM checker rejects broken + missing UTM when required |
| 69-E1 | E | Publish blocked if QA gate fails |
| 69-I1 | I | Change-order requires major; work paused flag |
| 69-E2 | E | A/B variant_group schedules two posts; report picks winner by MetricEntry |
| 69-E3 | E | Client export zip: content+metrics+mod log; no secrets |
| 69-I2 | I | Invoice overdue → collection draft only |
| 69-P1 | P | QA checklist visible on content before schedule |

---

## 5. NEW Sprint 70 — Agency golden e2e harness

**Why:** Unit/integration per sprint can pass while the **week-long autonomous agency** still fails.  
**Depends on:** 55, 66, 68, 53, 58 (fixtures). **Estimate:** 5–7 days.  
**Doc:** [`CURSOR-SPRINT-70-AGENCY-E2E-HARNESS.md`](CURSOR-SPRINT-70-AGENCY-E2E-HARNESS.md)

| ID | Layer | Case |
|---|---|---|
| 70-E1 | E | **Day-in-the-life:** enable brand → plan → draft → QA → schedule → publish → first comment → inbox spam hide → FAQ reply → metrics → brief — **0 owner msgs** |
| 70-E2 | E | **Major day:** legal comment + budget propose + MFA portal → exactly 3 majors, 0 silent executes |
| 70-E3 | E | **Crisis day:** spike → pause → halt → retract drill |
| 70-E4 | E | **Two-brand isolation:** parallel loops, fuzz leak |
| 70-E5 | E | **Restart:** kill mid `agency-ops`, boot reconcile, no double publish |
| 70-D1 | D | Expired token mid-week → reconnect majors, no fake posts |
| 70-P1 | P | Optional UI smoke through Command mode “run agency status” |

CI gate: `pytest tests/e2e/agency -q` required on agency PRs after 70 merges.

---

## 6. Miss-audit — did we miss anything?

### Covered (planned in 50–68 + 09/32)
Brain/memory/vault · mail · social publish · media · retract · marketing agent · autonomy · trust · CRM · ads/reports · client portal · billing basics · browser portals · community/moderation/DMs/strikes · deliverability · operator UI depth.

### Found missing → Sprint **69**
| Gap | Why it matters |
|---|---|
| **Publish QA gate** (links, UTM, legal disclaimer, tag check) | Agencies lose clients on broken links |
| **Rework / revision rate** metrics | Margin and quality signal |
| **Change order / out-of-scope** flag | Scope creep automation |
| **Evergreen recirculation** | Cadence without net-new creative every day |
| **A/B experiment runner** | variant_group exists; no winner logic |
| **Best-time-to-post hints** | From MetricEntry hours; advisory only |
| **Client archive/export pack** | Offboarding + disputes |
| **QBR / 30-60-90 templates** | Strategy cadence |
| **Collections nudges** | Invoices without dunning |
| **Vertical disclaimer library** (India finance/health) | Compliance macros |
| **Platform change log** | Algorithm/API breaks |
| **Time-to-verified-access KPI** | Onboarding ops metric |

### Found missing → Sprint **70**
| Gap | Why |
|---|---|
| Cross-sprint golden sims | Only way to prove “fully automatic” |
| Restart/double-publish e2e | Crash safety under agency load |

### Consciously out of scope (do not pretend)
| Item | Reason |
|---|---|
| Multi-employee RBAC / agency staff seats | Jarvis is single-user (CLAUDE.md); portal guests are clients only |
| GST e-invoicing filing / full accounting | 65; use export to CA |
| Auto CAPTCHA / auto MFA | 67 needs_human |
| Engagement pods / bought followers | Ban + ethics |
| Auto-appeal platform strikes against brand | 68 alert only |
| Full paid social listening firehose | Light alerts; buy later if needed |
| Native desktop apps for social | Browser/API only |
| LinkedIn **personal** member posting | Platform reality |
| Banking/UPI browser playbooks | Deny list |

### Still thin (acceptable v1; track)
| Item | Notes |
|---|---|
| Influencer/affiliate CRM | Can use Lead+Campaign tags in 63; dedicated later |
| Newsletter ESP (Mailchimp-class) | Channel enum + 52 mail; true ESP sprint later |
| SEO rank tracking depth | 64 light GSC only |
| Podcast hosting | Enum only |
| Link-in-bio CMS | Browser playbook candidate in 67 |
| Dark posts for ads | 64 propose via API when available |

---

## 7. Definition of Done — agency “fully automatic”

All must be green on fixtures (70-E1..E5) before owner live enablement:

1. One brand runs **7 simulated days** with autonomy on, **no routine owner input**.
2. Majors only for planted legal/spend/MFA/crisis.
3. Catalog sections 1–5 have at least one automated test each (map in 70 report).
4. Two-brand isolation fuzz clean.
5. `/halt` and misfire drills clean.
6. Brain pack + verify used on every draft in the sim.
7. SKILLS-CATALOG Agency row = **Working (fixture)** with evidence links.
8. Owner live smoke checklist signed (L cases) — not a merge blocker.

---

## 8. How to execute

1. One sprint PR at a time; ticket commits; both DBs.  
2. Every PR lists the **test IDs** from this matrix that are newly green.  
3. After 53+68+55+66: run Sprint 70 harness locally even if 70 PR not merged yet (catch integration debt early).  
4. Owner: start Meta/Google/WhatsApp app review **now** (parallel to W0).

---

## 9. Index of sprint docs

| # | Doc |
|---|---|
| 50–52, 09 | brain, vault, mail, browser |
| 53 | social connectors |
| 54 | agency operations |
| 55 | autonomy (major-only) |
| 56–61 | ops gate, retrieval, media, lifecycle, deliverability, trust |
| 62–65 | UI, CRM, ads, portal/billing |
| 66 | brain↔agency |
| 67 | browser portals |
| 68 | community/moderation |
| **69** | QA & remaining ops (**new**) |
| **70** | golden e2e harness (**new**) |
| — | [`SOCIAL-OPS-CATALOG.md`](SOCIAL-OPS-CATALOG.md) |
