# Cursor Sprint 28 — Privacy and Data Control Centre

**Status:** Proposed, 1 Dec 2026 · **Run order:** 20th  
**Depends on:** Sprints 13 (episodes), 17 (documents), 08 BRN-008 (privacy classes) merged  
**Estimate:** 5–7 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Sources:** `VISION.md` "what never changes", invariant 6, brain plan memory rules  
**Purpose:** Jarvis knows a lot about Dhruv. He must be able to see everything it holds, know where each item came from, export it, and delete it everywhere with one action:
- memory and episodes;
- conversations;
- documents and dataset exports;
- device reports.

## Starting point (verified 1 Dec 2026)

- **Memory:** inspect, correct and delete exist (`/api/v1/memory`).
- **Devices:** reports are deletable per device.
- **Missing:**
  - one place to see all stores;
  - retention per store;
  - "delete everywhere";
  - an audit view of what left the machine, and to which provider.
- **Telemetry** keeps every turn indefinitely.

## Tickets

### PRV-01 — Data inventory API

`GET /api/v1/data/inventory` returns, for each store:
- what it holds;
- count;
- oldest and newest record;
- retention rule;
- which providers have received data from it (from telemetry).

Stores covered: trajectories, memory, candidates, episodes, documents, dataset exports, device reports, mood, mission messages, backups.

**Acceptance:** an inventory test on seeded fixtures for every store.

### PRV-02 — Retention policies

A per-store retention setting (for example: trajectories 365 days, device reports 90, mood 365, documents until deleted, backups 14). A nightly job enforces it. Raw telemetry older than its retention is deleted after episodes are consolidated, so continuity survives.

**Acceptance:** retention tests per store; episodes keep working after source deletion (they are marked as sourced from deleted turns).

### PRV-03 — Delete everywhere

`DELETE /api/v1/data/subject?match=...` (text, document ID or date range):
- shows a preview of every matching item across stores;
- after confirmation, deletes them and their derived rows (embeddings, episode references, dataset exports);
- writes an audit marker without content.

**Acceptance:** a seeded fact appearing in a trajectory, a memory entry, an episode and an export is gone from all four and from search.

### PRV-04 — Export

`GET /api/v1/data/export` produces a zip of JSON files per store, plus the original documents if requested. Dhruv owns his data (D-022).

**Acceptance:** the export round-trips a schema check; no secrets (provider keys) are included.

### PRV-05 — Outbound data log

Every provider call records: provider, privacy class, which context sources were included (labels only, not content), and the token count. The Data page shows "what left the machine today", per provider.

**Acceptance:** a turn with private memory shows it was sent only to a `private-ok` provider; the log never contains content.

### PRV-06 — Data page in the UI

A Command-mode page (Sprint 22 components) with inventory, retention settings, outbound log, export and delete-everywhere with preview.

**Acceptance:** UI tests; delete requires typing a confirmation word.

### PRV-07 — Sensitive categories

A shared classifier, rule-based first, tags health, finance, identity and relationship content wherever it is stored. Tagged items:
- are excluded from `public-only` providers;
- are excluded from dataset exports unless consented per item.

**Acceptance:** classification tests; exclusion tests.

## Out of scope

- Multi-user features (single-user by design).
- Legal compliance certification.

## Done when

Dhruv can see, export and delete everything Jarvis holds, set how long each kind is kept, and see what was sent to which provider.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-28-PRIVACY-AND-DATA-CONTROL.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Deletion must cascade to derived data (embeddings, episodes, exports). Logs record labels and counts, never content. Preview before any delete.
