# Cursor Sprint 58 — Media & Creative Pipeline

**Status:** Proposed, 6 Dec 2026 · **Run order:** after Sprint 53 (consumed by `social.publish`)  
**Depends on:** Sprint 53 (publish pipeline binds media hashes), Sprint 46 (secrets — provider keys for image generation)  
**Estimate:** 8–11 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Why it exists:** every social post that performs has an image or video. The repo has **zero**
media capability: no asset store, no generation, no per-platform rendering. Sprint 53's approval
binds media hashes that nothing can produce yet. Without this sprint, the agency can post text
and nothing else — which is not "social media to the fullest".

**Record decision before coding:**

- **D-070 · Media lives on disk, hashes in the DB.** Original media files live under
  `JARVIS_MEDIA_ROOT` (never Git, never the database — D-017's reasoning at personal scale:
  a directory, not object storage, until the fleet needs shared blobs). Rows carry `sha256`,
  mime, dimensions, and provenance. Generated media is labelled `ai_generated` end to end.

## Tickets

### MED-01 — Asset store
1. `app/media/store.py`: `media_assets`: `asset_id`, `brand_id`, `kind` (`image|video|audio|doc|font|logo`), `path` (inside `JARVIS_MEDIA_ROOT`), `sha256` (unique), `mime`, `width`, `height`, `duration_s`, `bytes`, `origin` (`upload|generated|derived`), `generator` (model id or `none`), `alt_text`, `sensitivity`, `created_by`, `created_at`.
2. Upload API `POST /api/v1/media` (multipart — this is the one body type the HTTP guard refuses today, so the route gets its own explicit size/type allowlist and stays outside the generic block), plus listing/GET by id ( streamed, content-type correct).
3. Path jail identical to the vault: resolve, refuse traversal/symlinks; secret-shaped files refused.
4. Privacy inventory + erase integration: deleting a brand (Sprint 61) deletes its assets.

**Acceptance:** upload/download round-trip on both databases; duplicate upload returns the existing asset; traversal refused; erase removes rows and files.

### MED-02 — Generation via configured providers
1. `app/media/generate.py`: image generation through a provider adapter (Gemini image when `GEMINI_API_KEY` is set; honest `unavailable` otherwise — never a placeholder image pretending to be generated).
2. Every generation records: prompt, model, seed (if provided), cost estimate from the usage ledger, and `origin=generated`, `ai_generated=true`.
3. Brief→image: the marketing agent's `content.draft` (Sprint 54) may *attach a generation proposal* to a draft; the image is produced on approval of the draft's media plan, not silently.
4. Video: out of scope except **storyboard/shot-list text** (scripts the owner can shoot or feed to a tool later) — an honest boundary.

**Acceptance:** scripted-engine test: proposal → approval → fixture generator → asset stored with provenance; no key → `unavailable` surfaced in the draft, never a stub image.

### MED-03 — Per-platform rendering specs
1. `app/media/specs.py`: per-platform rendering table (aspect ratio, max size, safe areas, char limit interplay, alt-text requirement):
   - Instagram feed 1:1/4:5, story 9:16; LinkedIn 1.91:1–4:5; X 16:9; YouTube thumbnail 16:9 1280×720; blog hero 16:9.
2. `media.render(asset_id, platform)`: produces platform-cropped/letterboxed derivatives (`origin=derived`, parent link) using Pillow (already a dependency); never overwrites the original.
3. Alt text: required for publish when the platform spec says so; generated suggestions are proposals edited by the owner.

**Acceptance:** each spec renders a fixture image to the right dimensions; publish validation (Sprint 53) refuses a post whose media violates the platform spec, with the reason stated.

### MED-04 — Brand kit
1. `BrandProfile` gains (or references vault docs for) logo asset id, colour palette (hex list), font names, and do/don't visual rules ("no stock-photo handshakes").
2. `agency.brand_kit(brand_id)` READ tool; generation prompts are auto-augmented with palette/mood constraints; off-brand renders are flagged as proposals, not auto-saved.
3. Templates reference media slots: a channel template can require 1 hero image + alt text, and `content.draft` output includes a filled/empty media plan.

**Acceptance:** a draft for a brand with a kit cites the kit and produces a media plan; a brand without one states so; palette values never enter the model as instructions (fenced data).

### MED-05 — Retention and cost controls
1. Retention: derived renders pruned after 90 days (originals kept); media counts per brand capped (`JARVIS_MEDIA_MAX_PER_BRAND`, default 2,000) with the oldest-derivative eviction.
2. Budget: generation spends against the usage ledger under a `media` scope with a daily cap; exhaustion reports honestly and the media plan stays "proposed".

**Acceptance:** retention job prunes only `derived` rows; cap enforcement test; spend lands in the ledger with the `media` scope visible.

## Out of scope
- Video generation/rendering.
- Stock-photo licensing integrations.
- The media UI gallery (Sprint 22 shows whatever the API serves).

## Done when
- An approved content item carries rendered, spec-legal, alt-texted media with provenance, generated or uploaded, and publish binds exactly those hashes.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-58-MEDIA-PIPELINE.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Record decision D-070 before code. Generated media is always labelled ai_generated; a missing generation key is reported, never faked with a placeholder.
Implement MED-01..MED-05, failing test first, one commit per ticket, both databases. Open an unmerged PR to main.
```
