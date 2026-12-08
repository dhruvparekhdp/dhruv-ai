# Cursor Sprint 51 — Second Brain: Vault, Memory Graph, History Import

**Status:** Proposed, 6 Dec 2026 · **Run order:** 2nd of the 50-series (after Sprint 50)  
**Depends on:** Sprint 50 merged (memory v2 columns, episodes search)  
**Estimate:** 10–14 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Owner goal served:** "all latest knowledge, matching frontier-level skills" — Dhruv's own documents, notes, projects and years of ChatGPT/Claude history become retrievable, cited context for every answer.

## Starting point (verified 6 Dec 2026)

- Sprint 45 **SB-01 is done** (`c8cf133`, `tests/test_schema_reconcile.py`): one canonical schema for `episodes` and `memory_candidates`. SB-02..SB-09 were never built.
- `app/knowledge/packs.py` remains a single-table substring scan — the only "knowledge pack" today.
- `app/imports/claude_history.py` (untracked on `dev/marathon`) extracts user-authored candidates from Claude exports; `app/imports/claude_export.py` caps archives at **8 MB**, far below real exports.
- `app/imports/safe_zip.py` exists for archive safety.
- No `app/vault/`, no `knowledge_links`, no asset repository, no ingestion pipeline.

**Record decision before coding:**

- **D-064 · Vault source of truth is Markdown.** Files under `JARVIS_VAULT_ROOT` with versioned YAML frontmatter are canonical for notes; `vault_documents`/`vault_chunks`/indexes are derived and rebuildable. Filenames are never ids. (Absorbs Sprint 45's D-060 note — the `D-060` id itself is taken by public web reads.)

## Tickets

### SBV-01 — Dual-dialect vault store and hybrid search
1. `app/vault/store.py` + `app/vault/search.py`:
   - `vault_documents`: `doc_id`, `path`, `title`, `doc_type`, `status` (`active|draft|archived`), `projects` (JSON), `tags` (JSON), `source_type`, `source_refs` (JSON), `sensitivity` (`normal|private`), `owner`, `sha256`, `schema_version`, `created_at`, `updated_at`.
   - `vault_chunks`: `chunk_id`, `doc_id`, `chunk_no`, `text`, `sha256`, `embedding` (packed float32 base64 via `app/memory/embeddings.py`), `sensitivity`.
   - `vault_sources`: `source_id`, `uri`, `status`, `last_error`, `last_ingested_at`.
2. Full-text + vector RRF: SQLite FTS5 virtual table kept in sync by the store (no triggers); Postgres generated `tsvector` + GIN. Fuse FTS top-50 with cosine via RRF (`k=60`), degrade to FTS-only when fastembed is unavailable (say so in the result).
3. Filters: `project`, `doc_type`, `tag`, `sensitivity`, `status`, `date_from/date_to`.
4. Keep `app/knowledge/packs.py` working (it becomes a thin wrapper over `vault_documents` with `pack` as a tag) or migrate its callers — choose one and test it.

**Acceptance:** search tests on both databases: exact term, paraphrase (embedder available), metadata filters, sensitivity isolation.

### SBV-02 — Markdown `Dhruv-Vault/` sync and frontmatter
1. `app/vault/markdown.py`: read/write Markdown with YAML frontmatter (`id`, `title`, `type`, `status`, `projects`, `tags`, `source_type`, `source_references`, `sensitivity`, `owner`, `schema_version`) under `JARVIS_VAULT_ROOT` (default `./data/vault`).
2. Scaffold `00-Inbox/`..`08-Archive/` on explicit init only.
3. Path jail: resolve and refuse `..`, symlinks escaping the root, and secret-shaped paths (`.env`, `*.pem`, `*.key`).
4. Idempotent `sync_vault()`: detect add/update/delete by `sha256`; rebuild derived rows without overwriting human edits; emit `verified` links (SBV-04) from `[[wikilinks]]` and frontmatter.

**Acceptance:** Markdown → DB → Markdown round-trip preserves frontmatter and body; traversal/secret-file fixtures refused cleanly; re-sync is a no-op.

### SBV-03 — Ingestion pipeline
1. `app/vault/ingest.py`: inputs `.md`, `.txt`, `.pdf` (via the OCR adapter when `OCR_BASE_URL` is set — honest `unavailable` otherwise), `.docx` (clean refusal if the parser is absent), URLs (through `app/search/service.py`, netguard-hardened), structured JSON.
2. Pipeline: validate → store original → extract text/metadata → secret-scan via `app/memory/secrets.py` (quarantine hits, never index) → SHA-256 dedupe → propose folder/project/tags → draft into `00-Inbox/` (canonical moves need owner action) → chunk + index → status in `vault_sources`.
3. Failed extraction records `last_error` and retries idempotently without duplicate `doc_id`s.

**Acceptance:** duplicate input returns the existing `doc_id`; a secret-bearing fixture is quarantined; a failed extraction retries cleanly.

### SBV-04 — Memory graph (`knowledge_links`)
1. `app/vault/graph.py`, dual-dialect table: `link_id`, `from_type`, `from_id`, `relation`, `to_type`, `to_id`, `provenance` (`verified|inferred`), `source_ref`, `confidence`, `created_at`.
2. Node types: `memory, document, project, person, organization, decision, mission, goal, asset, source`. Relations: `belongs_to_project, references, derived_from, decided_in, supersedes, related_to, assigned_to, owned_by, depends_on`.
3. Vault sync emits `verified` links from wikilinks and frontmatter; agent-suggested links default `inferred`.
4. Helpers: `neighbors(node_type, node_id, depth=1..2)`, `backlinks(doc_id)`, `project_subgraph(project_id)`.

**Acceptance:** backlinks and 1–2 hop queries on both databases; `inferred` is always labelled; deleting a node removes its links.

### SBV-05 — Governed tools
`app/tools/cloud/vault.py`, following the registry's `@tool` + policy pattern:

| Tool | Capability / Risk / Policy |
|---|---|
| `vault.search(query, project?, doc_type?, tag?, limit?)` | READ / SAFE / read |
| `vault.read(doc_id)` | READ / SAFE / read |
| `vault.propose_draft(title, body, projects?, tags?)` | WRITE / SENSITIVE / internal_write — **only** into `00-Inbox/` with `status="draft"` |
| `vault.link(from_type, from_id, relation, to_type, to_id, source_ref?)` | WRITE / SENSITIVE / internal_write (links default `inferred`) |
| `project.context(project_id)` | READ / SAFE / read — bounded bundle: summary, active decisions, top docs, linked memories, open tasks |
| `source.resolve(source_id)` | READ / SAFE / read |

1. Wire `vault.search`, `vault.read`, `project.context`, `source.resolve` into `assistant.yaml` and `research.yaml`; `vault.link` into `memory.yaml`.
2. `private` documents/memories are dropped before any `public-only` provider (reuse the context-assembler privacy rule).
3. All retrieved vault text is fenced untrusted data.

**Acceptance:** permission tests prove no agent writes outside `00-Inbox/` without approval; private docs never reach a public-only provider; `assistant` cites `doc_id` + `path` in a scripted-engine test.

### SBV-06 — Vault, graph, project HTTP APIs + privacy
1. `app/vault/routes.py` behind `require_passcode`: `GET /api/v1/vault/search`, `GET /api/v1/vault/docs`, `GET /api/v1/vault/docs/{doc_id}`, `POST /api/v1/vault/ingest`, `POST /api/v1/vault/sync`, `POST /api/v1/vault/docs/{doc_id}/archive|restore`; `GET|POST /api/v1/graph/links`, `DELETE /api/v1/graph/links/{link_id}`; `GET /api/v1/projects/{project_id}/context`.
2. Register `vault_documents`, `vault_chunks`, `knowledge_links`, `assets` in `app/privacy/inventory.py` and `app/privacy/erase.py` ("delete everywhere" removes docs, chunks, links, embeddings).

**Acceptance:** API contract tests pass; erase removes a seeded doc and its chunks/links from search.

### SBV-07 — Personal asset repository
1. `app/vault/assets.py`: `asset_id`, `category` (`computer|phone|appliance|vehicle|invoice|warranty|insurance|subscription|other`), `name`, `vendor`, `serial_number`, `purchase_date`, `warranty_expires_at`, `renewal_date`, `amount`, `currency`, `doc_id`, `project_id`, `sensitivity`, `notes`, timestamps.
2. CRUD + `GET /api/v1/assets/renewals?days=30`. Serials and linked sensitive docs respect sensitivity and are excluded from public-only providers.

**Acceptance:** CRUD and 30-day renewal tests on both databases.

### IMP-01..IMP-07 — History import at real scale (executes Sprint 29)
1. **IMP-01:** `POST /api/v1/imports` accepts ChatGPT (`conversations.json` in zip) and Claude exports; quarantine dir outside Git, limits **2 GB uncompressed / 50,000 files** (raise `MAX_ARCHIVE_BYTES`), no traversal/symlinks, parser timeouts; metadata summary shown before parsing.
2. **IMP-02:** normalise into `imported_messages` (source, conversation id, title, timestamp, role, text, attachment refs); dedupe by content hash; secret detection quarantines messages; tag Sprint 28 sensitive categories.
3. **IMP-03:** candidates from **user-authored messages only**; assistant text may support, never originate. Local model (Ollama via `OLLAMA_BASE_URL`) preferred; a `public-only` provider is never used — a routing test proves it.
4. **IMP-04:** review at scale: group by topic/project, bulk accept/reject, show-source, side-by-side conflict display against accepted facts (uses Sprint 50's `disputed` status). API-complete even where the UI waits for Sprint 22.
5. **IMP-05:** optional monthly episodes from imports, marked `imported`, idempotent, with sources.
6. **IMP-06:** with per-import consent, user messages become writing-style examples (few retrieved per turn via the context assembler; never holdout).
7. **IMP-07:** one delete removes archive, messages, candidates, episodes, examples (privacy cascade test).

**Acceptance:** both export-format fixtures; secret detection; assistant-only claims produce no candidate; cascade delete; the whole import is removable in one action.

## Out of scope
- Vault/graph UI (Sprint 22).
- Secrets vault and key broker (Sprint 46).
- Fine-tuning (Sprint 11 gate).

## Done when
- A document ingested into the vault is answerable from chat with an exact `doc_id` + path citation; a fact imported from a real Claude export is recallable, reviewable, and deletable.
- `make check` + Postgres 16 pass; `docs/sprints/reports/SPRINT-51-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, docs/sprints/CURSOR-SPRINT-45-SECOND-BRAIN-VAULT-AND-MEMORY.md (for context; SB-01 is already merged), and docs/sprints/CURSOR-SPRINT-51-SECOND-BRAIN-VAULT-AND-HISTORY-IMPORT.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Record decision D-064 in docs/DECISIONS.md before code.
Build SBV-01..SBV-07, then IMP-01..IMP-07, one commit per ticket, failing test first, both databases. make check + Postgres 16, then docs/sprints/reports/SPRINT-51-REPORT.md. Open an unmerged PR to main.
```
