# Cursor Sprint 64 — Ads, Analytics Aggregation, and Performance Reporting

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 53 (adapter pattern) and 58 (creatives);
pairs with Sprint 54 reporting brief  
**Depends on:** Sprint 53 (social adapter contract + secrets), Sprint 54, Sprint 46 (secrets), Sprint 40 (PCC)  
**Estimate:** 11–15 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** paid media and analytics under the same roof as organic social — AI proposes
optimisations; owner (or standing grant) approves spend changes.

## Starting point

- `AccessPlatform` names `meta_ads`, `google_ads`, `google_analytics`.
- Campaign / KPI / MetricEntry exist; nothing pulls platform numbers; nothing mutates ad objects.
- Social adapters (53) establish the pattern this sprint reuses for ads/analytics.

**Hard platform facts**

| Platform | Read metrics | Mutate campaigns | Notes |
|---|---|---|---|
| Meta Marketing API | yes with app + ad account | yes — **DANGEROUS** | App review; Business Manager |
| Google Ads API | yes | yes — **DANGEROUS** | Developer token; MCC linkage |
| GA4 Data API | yes | N/A (read) | Property access |
| Search Console | yes | N/A | SEO watch light |

**Record decisions before coding:**

- **D-079 · Ad mutations are always proposals first.** Creating/pausing/budget-changing an ad
  object requires an approval card binding account, entity ids, before/after JSON, and max spend
  delta. There is no agent bypass. Standing grants (55) may cover `ads_pause_loser` and
  `ads_apply_approved_budget` only after two clean weeks — never day one.
- **D-080 · Metrics are pulled, never invented.** Missing connector → MetricEntry not written;
  reports say `unavailable` for that source. Fabricated KPIs are a bug.

## Tickets

### ADS-01 — Ads account model + adapters

1. `app/ads/base.py`: `AdsAdapter` — `auth_status`, `list_campaigns`, `list_adsets`,
   `metrics(range)`, `propose_change(change_spec)` (returns dry-run diff only),
   `apply_change(change_spec)` (live — behind approval).
2. Fixture adapters for `meta_ads` and `google_ads`; live modules activate only with secrets.
3. `ads_accounts` table: brand_id, platform, external_account_id, auth status, secret refs,
   currency, daily_spend_cap_cents (owner-set soft cap).

**Acceptance:** fixtures only in tests; unconfigured → honest refuse; secret never in responses.

### ADS-02 — `ads.*` tools

1. READ: `ads.overview`, `ads.campaigns`, `ads.metrics`.
2. WRITE/DANGEROUS: `ads.propose_change` (stores `agy_ad_proposals`), `ads.apply_proposal`
   (approval-bound hash of proposal id + payload).
3. Wire into `marketing` and `analyst` allowlists (analyst read-only).

**Acceptance:** apply without approval refused; proposal audit row always written.

### ADS-03 — Metrics aggregator

1. Job `agency-metrics` daily (IST): pull social (53), ads, GA4 (when configured) into MetricEntry
   with `source` and `external_id`; dedupe by (brand, source, external_id, day).
2. Soft SEO watch: optional Search Console queries → ResearchNote + KPI `organic_clicks` when
   configured; else skip honestly.
3. Health on `/api/v1/system` integrations: `ads`, `analytics` counts.

**Acceptance:** idempotent daily run; partial source failure doesn't wipe others.

### ADS-04 — Performance narrative report

1. `agency.performance_report(brand_id, range)` → structured report: KPI table from MetricEntry,
   anomalies (WoW > threshold), sources list, AI narrative **only over retrieved numbers**
   (verify step: no number in narrative absent from table).
2. Persist as `agy_reports` (id, brand_id, period_start/end, body_markdown, sources_json,
   created_at); mail.draft attachment path for client send (52).
3. UI Insights tab (62): list reports + generate button (creates mission or sync tool call).

**Acceptance:** scripted engine cannot invent a +40% claim without metric row; empty sources →
  short honest report.

### ADS-05 — Budget and anomaly alerts

1. Alert when projected monthly spend > retainer ads allotment or daily_spend_cap.
2. Alert when CPA/ROAS worsens beyond brand threshold for 3 days — advisory only; engine/owner
   decides (same pattern as market-watch advisories).
3. Telegram/in-app inbox; never auto-spend.

**Acceptance:** thresholds tested; alert text includes brand and figures from MetricEntry.

### ADS-06 — Creative ↔ ads linkage

1. Link ContentItem / media assets (58) to ad proposal creatives by asset hash.
2. Reject apply if creative asset missing or brand kit violation (logo safe-area) when 58 present.

**Acceptance:** fixture proposal blocked without media; passes with linked asset.

## Out of scope

- Fully autonomous media buying, ChatGPT Ads (note as future adapter), invoice generation (65).

## Kickoff prompt

```
Implement Cursor Sprint 64 (Ads, Analytics, Reporting) per
docs/sprints/CURSOR-SPRINT-64-ADS-ANALYTICS-AND-REPORTING.md and CURSOR-SPRINT-RULES.md.
Record D-079/D-080 first. Fixture adapters only in CI. Ad apply is approval-bound. Reports
must not invent metrics. Open a PR; do not merge.
```
