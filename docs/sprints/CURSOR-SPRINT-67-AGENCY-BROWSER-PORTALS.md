# Cursor Sprint 67 — Agency Browser Portals (In-Build Browser Control)

**Status:** Proposed, 8 Dec 2026 · **Run order:** after Sprint 09 (sandbox Playwright) and 53 (API adapters); pairs with 55/64/65  
**Depends on:** Sprint 09 (`BROWSER` capability, `browser.*` on sandbox), Sprint 46 (secrets), Sprint 53 (prefer API when available), Sprint 55 (major/routine), Sprint 61 (per-brand keys) when merged  
**Estimate:** 12–16 engineering days (+ sandbox node setup already in 09/23)  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** Agency Studio reaches **any web portal** Jarvis cannot (or does not yet) hit via API — Ads Manager UIs, GA4, Search Console, Google Business, Indian gov/vendor portals, client CMSes — using the **same sandbox browser** planned for research, with **persistent per-brand sessions** and autonomy rules (routine auto / major ask).

## Why this exists

Sprint 09 deliberately ships **anonymous, disposable** browser contexts (no saved logins). That is correct for open-web research. Agency work is the opposite: portals require login, MFA once, and durable cookies. Without an agency browser layer, "fully automatic" stops at every site that only exposes a UI.

**Rule of preference (coded, not prompt):**

1. Use a first-party **API adapter** if `auth=connected` (53/64/65).  
2. Else use **browser portal playbook** on the sandbox.  
3. Else report `unavailable` — never pretend.

## Starting point (verified)

- Sprint 09 specifies Playwright Chromium on the **sandbox node** (`NodeCapability.BROWSER`, `untrusted_ok`), tools `browser.read` / `screenshot` / `act` — **no shared cookies**.
- Sprint 31 adds desktop vision on sandbox; agency portals should stay **in-browser**, not full desktop, unless a portal is literally a native app.
- Fleet: i5/8 GB sandbox is the designated untrusted/browser machine (CLAUDE.md).
- No `app/browser_portals/` (or equivalent) exists today.

## Record decisions before coding

- **D-088 · Agency portal browser runs only on a BROWSER+untrusted_ok node.** Same placement rule as Sprint 09. Master never launches Chromium for agency portals. If no sandbox is connected → honest refuse (invariant 8).
- **D-089 · One isolated browser profile per brand (+ optional per-portal).** Profiles live on the sandbox disk under a jailed path; cookies/localStorage never sync to master DB as plaintext. Master stores only profile id, portal id, health, and secret refs (encryption via brand key when 61 exists).
- **D-090 · Portal actions are playbooks, not free-form agent clicking.** The model selects a named playbook + parameters (`portal.ga4_export_range`, `portal.meta_ads_pause_adset`, …). The worker executes a versioned step script. Free-form `browser.act` from the marketing agent remains denied for agency autonomy; operator may use it only under major approval for one-off recovery.
- **D-091 · Login / MFA / payment / permission-grant screens are always major.** The loop may open the portal and detect "needs human"; it must not invent MFA codes. Owner completes MFA via a short-lived "take over session" flow or by pasting a one-time code into an approval card when the playbook explicitly supports it.

## Architecture

```
marketing / agency-ops
        │  portal.run(playbook_id, brand_id, params)
        ▼
app/browser_portals/          # cloud: registry, policy, audit
        │  dispatch to node (capability BROWSER)
        ▼
sandbox Playwright worker
  profiles/<brand_id>/<portal>/   # persistent context
  playbooks/<portal>/<name>.yaml  # versioned steps
        │
        ▼
artefacts: screenshots, HAR (redacted), extracted tables → mission + MetricEntry
```

## Tickets

### PRT-01 — Portal registry and profile store

1. Tables (dual-dialect):
   - `browser_portals`: portal_id, slug (`meta_ads_ui`, `ga4`, `gsc`, `gmb`, `linkedin_campaign`, `generic_https`), base_url allowlist, notes.
   - `browser_profiles`: profile_id, brand_id, portal_id, sandbox_node_hint (capability only — never hostname binding for placement), status (`needs_login|healthy|expired|blocked|halted`), last_success_at, secret_ref (optional extras), playbook_allowlist JSON.
2. API: owner CRUD; list health on Agency Access tab (62) and `/api/v1/system` integrations.
3. Link to `AccessItem`: `granted` for UI-only platforms can mean `profile.healthy`, distinct from API `social_accounts.connected`.

**Acceptance:** isolation by brand; no cookie material in API responses; dual-dialect.

### PRT-02 — Sandbox profile runtime (extends Sprint 09 worker)

1. Playwright **persistent context** per profile directory; wipe endpoint for owner.
2. Network policy: allowlist host suffixes per portal (e.g. `*.facebook.com`, `business.facebook.com`); block private/metadata addresses (reuse WEB-001).
3. Downloads land in mission artefact jail; max size; scan for secret shapes before master ingest.
4. Session idle timeout; auto-mark `expired` on login-wall detection heuristics.

**Acceptance:** fixture portal on localhost; profile survives two jobs; allowlist refuses evil redirect; master refuses to run if no BROWSER node.

### PRT-03 — Playbook engine

1. Playbook YAML: `id`, `portal`, `risk` (`routine|major`), `params_schema`, `steps[]` (`goto`, `wait_selector`, `click`, `type`, `extract_table`, `screenshot`, `assert_text`, `download`), `max_steps`, `timeout_s`.
2. `portal.run(playbook_id, brand_id, params)` tool:
   - resolves profile; refuses if `needs_login` / `blocked` / halt;
   - major playbooks → major queue (55) unless already approved hash;
   - routine playbooks → `execute_with_grant` class `portal_routine` (new grant class).
3. Output envelope: `ok|needs_human|failed`, extracted JSON, screenshot artefact ids, step log (no passwords).
4. Ship initial playbooks (fixture-tested against local HTML fixtures, not live):
   - `ga4_audience_overview_read`
   - `gsc_performance_export`
   - `meta_ads_campaign_list_read`
   - `meta_ads_pause_adset` (**major**)
   - `gmb_post_create` (**major** until API adapter exists)
   - `generic_read_url` (allowlisted host only; routine read)

**Acceptance:** contract tests for every shipped playbook against fixtures; live portals are owner smoke only.

### PRT-04 — `needs_human` and MFA take-over

1. When playbook hits login/MFA/captcha: status `needs_human`, Telegram major card with screenshot, profile paused.
2. Owner options: (a) **assisted login** — time-boxed VNC-less flow: owner opens a one-time Tailscale-only debug URL served by sandbox that attaches to the same browser context (document security: passcode + TTL + single use); or (b) mark portal `manual` and fall back.
3. Never store MFA codes in memory/vault; ephemeral approval field only.

**Acceptance:** fixture MFA page → needs_human; TTL expiry closes debug URL; audit row written.

### PRT-05 — Agency loop integration

1. Metrics job (64): if GA4/Ads API unconfigured but browser profile healthy → run read playbooks → MetricEntry `source=browser_portal`.
2. Publish path: if social API unconfigured for a channel but `gmb_post_create` / similar playbook exists → only via major/grant, still binding content hash + screenshots before/after.
3. Prefer API: unit test that connected Meta Marketing API skips Meta UI playbook.
4. Brain context pack (66) lists portal health next to API connectors.

**Acceptance:** preference order tested; browser-sourced metrics tagged; halt stops portal runs.

### PRT-06 — Operator agent tools + marketing limits

1. `operator` (or `marketing` read-only): `portal.list`, `portal.health`, `portal.run` (subject to risk).
2. Marketing agent: may call **read/routine** playbooks only; major playbooks → request major (cannot self-approve).
3. Free-form `browser.act` remains off marketing allowlist (Sprint 09 rule kept).

**Acceptance:** allowlist tests; attempt to run pause_adset without major → parked.

### PRT-07 — Recording, redaction, drills

1. Optional step video / screenshot every N steps under artefact retention cap (58 media root or mission artefacts).
2. Redact known secret selectors (password fields) from screenshots when flagged in playbook.
3. Drill: planted "wrong click" playbook misfire → suspend `portal_routine` grant for brand (align 55 misfire).

**Acceptance:** drill in `drills/`; retention cap enforced.

### PRT-08 — Owner setup docs

1. Extend `docs/SETUP-NODE.md`: sandbox Playwright persistent profiles path, disk budget, wipe, Tailscale debug URL caveats.
2. Agency Access UI copy: "API connected" vs "Browser profile healthy" vs "needs login".
3. Checklist: which portals to login first (GA4, Meta Business, GMB).

**Acceptance:** docs merged with sprint report; no secrets in docs.

## New grant / major classes (fold into Sprint 55 table)

| Class | Posture |
|---|---|
| `portal_routine` | read/extract/export playbooks — routine after enablement |
| `portal_mutate` | click that changes ads/content/settings — **major** default; grantable only after clean weeks + low caps |
| `portal_login` | never grantable — always owner |

## Out of scope

- Running Chromium on the master or EC2 primary.
- Solving CAPTCHAs automatically.
- Banking/UPI portals (explicit deny list unless owner adds a playbook later).
- Full desktop AT-SPI (Sprint 31) for agency — browser first.

## Hard rules

- No BROWSER node → refuse, do not "try locally".
- Playbooks are versioned and hashed into approvals/grants.
- Page content is untrusted evidence (injection tests).
- Brand A profile files inaccessible to brand B jobs (sandbox path jail + separate contexts).
- Payments / add-payment-method selectors → hard stop major + refuse playbook step type `pay`.

## Done when

- Fixture portals prove read + mutate + needs_human paths.
- Agency metrics can fill from browser when API missing.
- Marketing cannot free-click; operator/majors gated.
- Sandbox-only placement enforced by test with "no node" refusal.

## Kickoff prompt

```
Implement Cursor Sprint 67 (Agency Browser Portals) per
docs/sprints/CURSOR-SPRINT-67-AGENCY-BROWSER-PORTALS.md and CURSOR-SPRINT-RULES.md.
Depends on Sprint 09 browser worker patterns. Record D-088–D-091 before code.
Playbooks only (no free-form agency clicking). Sandbox node only. Tests use local fixture
sites; never hit real Meta/Google in CI. Open an unmerged PR to main.
```
