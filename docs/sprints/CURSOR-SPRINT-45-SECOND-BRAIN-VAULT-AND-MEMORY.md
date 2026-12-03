# Cursor Sprint 45 — Second Brain: Knowledge Vault, Memory Graph & Project Context

**Status:** Proposed, 2 Dec 2026  
**Depends on:** `dev/marathon` (`221a89f`) / Sprints 10, 12, 13, 20, 28, 40 foundations merged  
**Estimate:** 10–14 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Source spec:** `dhruv-ai/docs/architecture/dhruv-ai-second-brain-architecture-roadmap.md` (reconciled against the live codebase on 2 Dec 2026)  
**Purpose:** Deliver the P0 Second Brain foundation on top of Jarvis's existing orchestrator, memory, and permission layers without replacing any working subsystem:
1. Reconcile the duplicate `episodes` and `memory_candidates` schemas introduced during the brain/sprint stack merge.
2. Build the Markdown-first, dual-dialect Knowledge Vault (`Dhruv-Vault/` + `vault_documents` / `vault_chunks` with SQLite FTS5, Postgres `tsvector` GIN, and `fastembed` RRF).
3. Upgrade `app/memory/` with categories, importance scoring, contradiction preservation (`disputed`), and a relational Memory Graph (`knowledge_links` with `verified` vs `inferred` provenance).
4. Expose governed agent tools (`vault.*`, `project.context`, `source.resolve`) and HTTP APIs integrated with `app/privacy/`.
5. Add the Personal Asset Repository (`assets` for hardware, warranties, invoices, and subscriptions).

---

## Starting point (verified 2 Dec 2026)

Fact-checked on `dev/marathon` (`221a89f`):
- **Working & preserved:**
  - `app/memory/store.py`, `search.py`, `embeddings.py`, `secrets.py`: Scoped (`user`/`project`/`mission`) memory with provenance, `superseded_by` history, local ONNX `fastembed` (`all-MiniLM-L6-v2`, 384-d), in-Python BM25 + cosine RRF (`k=60`), and credential rejection.
  - `app/brain/context.py` & `app/brain/routes.py`: Bounded per-turn context assembly and `/api/v1/memory/candidates*` + `/api/v1/brain/episodes*` routes.
  - `app/permissions/policy.py`, `app/privacy/inventory.py`, `app/privacy/erase.py`, `app/core/provider_secrets.py`: Policy table seeding, data inventory/erase, and Fernet key-at-rest pattern.
  - **42/42** tests pass in `tests/test_memory.py`, `tests/test_brain.py`, `tests/test_knowledge.py`.
- **Critical bug found:**
  - `app/brain/episodes.py` and `app/continuity/episodes.py` both run `CREATE TABLE IF NOT EXISTS episodes` with **incompatible columns**.
  - `app/brain/candidates.py` and `app/continuity/candidates.py` both run `CREATE TABLE IF NOT EXISTS memory_candidates` with **incompatible columns**.
- **Stubs / gaps:**
  - `app/knowledge/packs.py` only has a single `knowledge_chunks` table with a full-table linear substring scan (no FTS5, no `tsvector`, no vector ranking, no Markdown vault, no ingestion pipeline).
  - `app/projects/registry.py` is a 15-line static list (`jarvis`, `crypto-engine`, `nse-engine`, `docai`).
  - No Memory Graph (`knowledge_links`), no contradiction `disputed` state, no Personal Asset Repository, and no governed `vault.*` / `project.context` tools.

---

## Architecture & Research Decisions (Record in `docs/DECISIONS.md` before coding)

- **D-058 · Keep `app/memory/` + relational graph; defer Hindsight:** Vectorize's Hindsight (`vectorize-io/hindsight`) requires Docker + Postgres `pgvector` + an external service, which breaks Jarvis's zero-Docker SQLite test suite (`D-002`, `CURSOR-SPRINT-RULES.md`) and `D-009` ("Memory is a tool, not shared state"). We keep `app/memory/`, adopt Hindsight's strongest concepts (typed memory categories, explicit contradiction/dispute tracking, relational graph links, and episode consolidation) inside dual-dialect SQLite/Postgres, and only re-evaluate Hindsight if `app/memory/` exceeds ~50k entries.
- **D-059 · Canonical `episodes` and `memory_candidates` schemas:** `app/brain/episodes.py` and `app/brain/candidates.py` are the canonical owners of `episodes` and `memory_candidates` (or unified into one schema supporting both session and day/week rollups) so `init_db()` never collides across modules.
- **D-060 · Vault source of truth:** Markdown files in `JARVIS_VAULT_ROOT` (`Dhruv-Vault/`) with versioned YAML frontmatter (`schema_version: 1`, stable `id`) are the human-readable source of truth for notes; database tables (`vault_documents`, `vault_chunks`, `vault_sources`) and FTS/vector indexes are derived and rebuildable. Filenames are never unique IDs.

---

## Tickets

### SB-01 — Reconcile duplicate `episodes` and `memory_candidates` schemas (P0 Bugfix)
1. Audit all callers of `app/brain/episodes.py` vs `app/continuity/episodes.py`, and `app/brain/candidates.py` vs `app/continuity/candidates.py`.
2. Consolidate onto one canonical schema per table (`episodes` and `memory_candidates`) that supports both session/period roll-ups and trajectory-linked candidates, with additive `ALTER TABLE` migration in `init_db()` for existing SQLite/Postgres DBs.
3. Remove or delegate the duplicate module so both code paths share one store and pass all existing tests in `tests/test_brain.py` and `tests/test_briefing_delivery.py` on SQLite and Postgres 16.

**Acceptance:** Calling `init_db()` across all modules in any order succeeds on SQLite and Postgres 16 with zero column-mismatch errors.

### SB-02 — Dual-dialect Vault store & hybrid search (`vault_documents`, `vault_chunks`, `vault_sources`)
1. Create `app/vault/store.py` and `app/vault/search.py` (preserving `app/knowledge/packs.py` compatibility or migrating callers cleanly):
   - `vault_documents`: `doc_id`, `path`, `title`, `doc_type`, `status` (`active`/`draft`/`archived`), `projects` (JSON), `tags` (JSON), `source_type`, `source_refs` (JSON), `sensitivity` (`normal`/`private`), `owner`, `sha256`, `schema_version`, `created_at`, `updated_at`.
   - `vault_chunks`: `chunk_id`, `doc_id`, `chunk_no`, `text`, `sha256`, `embedding` (packed float32 base64 via `app/memory/embeddings.py`), `sensitivity`.
   - `vault_sources`: `source_id`, `uri`, `status`, `last_error`, `last_ingested_at`.
2. **Full-text + Vector RRF:**
   - SQLite: FTS5 virtual table `vault_chunks_fts` kept in sync by `app/vault/store.py` (no triggers).
   - Postgres: generated `tsvector` column + GIN index.
   - Fuse top-50 FTS candidates with cosine similarity via RRF (`k=60`), degrading cleanly to FTS-only when `fastembed` is unavailable.
3. Support filters: `project`, `doc_type`, `tag`, `sensitivity`, `status`, `date_from`/`date_to`.

**Acceptance:** Search tests pass on both SQLite and Postgres 16 (exact term, paraphrase when embedder available, metadata filters, sensitivity isolation).

### SB-03 — Markdown-first `Dhruv-Vault/` sync & frontmatter parser
1. Implement `app/vault/markdown.py` to read/write Markdown files under `JARVIS_VAULT_ROOT` (default `./data/vault`) with versioned YAML frontmatter (`id`, `title`, `type`, `status`, `projects`, `tags`, `source_type`, `source_references`, `sensitivity`, `owner`, `schema_version`).
2. Scaffold default folders on explicit init (`00-Inbox/` through `08-Archive/`), configurable without code changes.
3. Path traversal guard: resolve and reject `..`, symlinks escaping `JARVIS_VAULT_ROOT`, and secret-shaped paths (`.env`, `*.pem`, `*.key`).
4. Idempotent `sync_vault()` that detects added/updated/deleted files by `sha256` and rebuilds derived DB rows/indexes without overwriting human edits.

**Acceptance:** Round-trip Markdown -> DB -> Markdown preserves frontmatter and body; path-traversal and secret-file tests refuse cleanly.

### SB-04 — Document ingestion pipeline & retryable extraction
1. Implement `app/vault/ingest.py`:
   - Supported inputs: `.md`, `.txt`, `.pdf` (via `OCR_BASE_URL` / DocAI adapter when configured, honest unavailable otherwise), `.docx` (optional `python-docx` or clean refusal if absent), URLs (via `app/search/service.py` `netguard`-hardened fetch), and structured JSON records.
   - Pipeline: authenticate/validate -> store original safely -> extract text & metadata -> secret-scan via `app/memory/secrets.py` (quarantine hits, never index) -> SHA-256 deduplicate -> propose folder/project/tags -> write draft to `00-Inbox/` (canonical moves require approval) -> index chunks -> record status in `vault_sources`.
2. Failed extractions record `error` in `vault_sources` and retry idempotently without creating duplicate `doc_id` rows.

**Acceptance:** Duplicate input returns existing `doc_id`; secret-containing fixture is quarantined; failed extraction retries cleanly.

### SB-05 — Hybrid Memory v2: Categories, Importance & Contradiction Handling
1. Extend `app/memory/store.py` (`_ADDED_COLUMNS` additive migration):
   - `category`: `personal | episodic | project | semantic | operational` (default `semantic`).
   - `importance`: `REAL DEFAULT 0.5` (0.0–1.0).
   - `status`: `active | superseded | disputed | deleted` (default `active`).
2. Add semantic/key contradiction detection in `app/memory/store.py`:
   - When a new fact conflicts with an existing `active` fact on the same `scope`/`mem_key` (or high-similarity contradiction candidate) and `auto_supersede=False`, mark the conflict as `disputed` and preserve both rows with provenance instead of silently overwriting.
3. Update `app/memory/search.py` to support optional `category` filter and time/importance-aware tie-breaking while preserving existing scope isolation (`D-043`).

**Acceptance:** Existing `tests/test_memory.py` stays green; new tests verify `category`, `importance`, and non-destructive `disputed` conflict preservation on SQLite and Postgres 16.

### SB-06 — Relational Memory Graph (`knowledge_links`)
1. Create `app/vault/graph.py` with table `knowledge_links` (dual-dialect SQLite + Postgres):
   - `link_id`, `from_type`, `from_id`, `relation`, `to_type`, `to_id`, `provenance` (`verified | inferred`), `source_ref`, `confidence`, `created_at`.
   - Valid node types: `memory`, `document`, `project`, `person`, `organization`, `decision`, `mission`, `goal`, `asset`, `source`.
   - Valid relations: `belongs_to_project`, `references`, `derived_from`, `decided_in`, `supersedes`, `related_to`, `assigned_to`, `owned_by`, `depends_on`.
2. Parse `[[wikilinks]]` and frontmatter `source_references` / `projects` during vault sync to emit `verified` links; agent-suggested links default to `inferred` unless backed by a source ID.
3. Query helpers: `neighbors(node_type, node_id, depth=1..2)`, `backlinks(doc_id)`, and `project_subgraph(project_id)`.

**Acceptance:** Backlinks and 1–2 hop neighbor queries work on SQLite and Postgres; `inferred` links are always labelled `provenance="inferred"`.

### SB-07 — Governed Agent & Project Context Tools
1. Add tools in `app/tools/cloud/vault.py` (following `CLAUDE.md` `@tool` + `PolicyLevel` + `Capability` + `Risk`):
   - `vault.search(query, project?, doc_type?, tag?, limit?)` (`READ`, `SAFE`, `PolicyLevel.READ`)
   - `vault.read(doc_id)` (`READ`, `SAFE`, `PolicyLevel.READ`)
   - `vault.propose_draft(title, body, projects?, tags?)` (`WRITE`, `LOW`, `PolicyLevel.INTERNAL_WRITE` — writes ONLY to `00-Inbox/` with `status="draft"`; canonical vault writes require approval)
   - `vault.link(from_type, from_id, relation, to_type, to_id, source_ref?)` (`WRITE`, `LOW`, `PolicyLevel.INTERNAL_WRITE`)
   - `project.context(project_id)` (`READ`, `SAFE`, `PolicyLevel.READ` — returns bounded bundle: summary, active decisions, top vault docs, linked memories, open tasks/missions, sensitivity-filtered)
   - `source.resolve(source_id)` (`READ`, `SAFE`, `PolicyLevel.READ`)
2. Wire `vault.search`, `vault.read`, `project.context`, `source.resolve` into `app/agents/definitions/assistant.yaml` and `research.yaml`; wire `vault.link` into `memory.yaml`.
3. Privacy gate: `private` vault documents/memories are stripped before escalating to `public-only` providers (reusing `app/brain/context.py` privacy rules).
4. Wrap all retrieved vault text as untrusted data (prompt-injection boundary, Doc §14).

**Acceptance:** Permission tests verify agents cannot write outside `00-Inbox/` without approval, private docs never leak to public-only providers, and `assistant` cites `doc_id` + `path` in a scripted-engine test.

### SB-08 — Vault, Graph & Project HTTP APIs + Privacy Integration
1. Mount routes in `app/vault/routes.py` (behind `require_passcode`):
   - `GET /api/v1/vault/search`, `GET /api/v1/vault/docs`, `GET /api/v1/vault/docs/{doc_id}`, `POST /api/v1/vault/ingest`, `POST /api/v1/vault/sync`, `POST /api/v1/vault/docs/{doc_id}/archive`, `POST /api/v1/vault/docs/{doc_id}/restore`.
   - `GET /api/v1/graph/links`, `POST /api/v1/graph/links`, `DELETE /api/v1/graph/links/{link_id}`.
   - `GET /api/v1/projects/{project_id}/context`.
2. Register `vault_documents`, `vault_chunks`, `knowledge_links`, and `assets` in `app/privacy/inventory.py` and `app/privacy/erase.py` so "delete everywhere" removes documents, chunks, links, and embeddings cleanly.

**Acceptance:** API contract tests pass; `privacy/erase` removes a seeded vault doc and its chunks/links from search.

### SB-09 — Personal Asset Repository (`assets`)
1. Create `app/vault/assets.py` with dual-dialect `assets` table:
   - `asset_id`, `category` (`computer`, `phone`, `appliance`, `vehicle`, `invoice`, `warranty`, `insurance`, `subscription`, `other`), `name`, `vendor`, `serial_number`, `purchase_date`, `warranty_expires_at`, `renewal_date`, `amount`, `currency`, `doc_id` (optional link to vault invoice/manual), `project_id`, `sensitivity`, `notes`, `created_at`, `updated_at`.
2. Add CRUD + upcoming-renewal query (`GET /api/v1/assets`, `POST /api/v1/assets`, `GET /api/v1/assets/renewals?days=30`).
3. Ensure `serial_number` / sensitive asset docs respect `sensitivity` access rules and are excluded from `public-only` providers.

**Acceptance:** CRUD and 30-day renewal/warranty expiry tests pass on SQLite and Postgres 16.

### SB-10 — `[OWNER]` Vault Path, Initial Seed & Hindsight Gate
- **[OWNER]** Choose `JARVIS_VAULT_ROOT` on the home server / Mac and provide initial `01-Personal/` and `02-Projects/` Markdown seed notes.
- **[OWNER]** Review default `permission_policy` levels for `vault.*` tools.
- **[OWNER]** Decide whether to run a comparative retrieval benchmark against `vectorize-io/hindsight` after 1,000+ real memories/chunks are accumulated.

---

## Out of scope

- Second Brain UI / visual graph explorer (Sprint 22).
- Full Secrets Vault rotation & SSH/API key broker (follow-on Sprint 46, building on `app/core/provider_secrets.py`).
- Multi-device offline sync conflict UI (Sprint 16 / 23).

---

## Done when

- `episodes` and `memory_candidates` schema collision is resolved and tested on both SQLite and Postgres 16.
- Jarvis can ingest a Markdown/text/URL/PDF document into `Dhruv-Vault/`, associate it with a project, link it in `knowledge_links`, search it via FTS + vector RRF, and answer a project question citing the exact `doc_id` and source path.
- `make check` and `JARVIS_TEST_DATABASE_URL=... .venv/bin/python -m pytest -q` pass with zero skipped or relaxed assertions.

---

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/MASTER-PLAN.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-45-SECOND-BRAIN-VAULT-AND-MEMORY.md in full.

First report: current branch, HEAD, and git status. Do not edit the nested dhruv-ai/ clone.
Record decisions D-058, D-059, and D-060 in docs/DECISIONS.md before writing code.
Start with SB-01 (reconciling the duplicate episodes and memory_candidates schemas) with a failing test first, then proceed ticket-by-ticket through SB-09, one commit per ticket (<TICKET-ID>: <summary>). Run make check and the Postgres 16 test suite before writing docs/sprints/reports/SPRINT-45-REPORT.md. Leave SB-10 items clearly listed under Owner steps outstanding.
```
