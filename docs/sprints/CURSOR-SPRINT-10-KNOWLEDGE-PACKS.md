# Cursor Sprint 10 — Knowledge Packs

**Status:** Proposed, 1 Dec 2026  
**Roadmap:** [`docs/brain/DOMAIN-BRAIN-ROADMAP.md`](../brain/DOMAIN-BRAIN-ROADMAP.md)  
**Estimate:** 8–12 engineering days, plus owner time to choose and supply documents  
**Purpose:** Give Jarvis deep, cited knowledge of Dhruv's own domains: code, trading, agency building, content creation and e-commerce. Add an offline general reference. Packs are curated document collections searched per question. They are not training data and not personal memory.

## Three stores, three jobs

| Store | Holds | Written by | Example question |
|---|---|---|---|
| Memory (`app/memory/`) | Facts and preferences about Dhruv and his projects, with provenance | User, reviewed agent proposals | "Which broker do I use?" |
| Knowledge packs (this sprint) | Documents: repo docs, playbooks, past work, reference text | Ingestion from sources listed in a pack manifest | "How does our signal engine resolve news events?" |
| Live tools | Current state: devices, world feed, search, prices | Tools at question time | "What's happening in Iran today?" |

Do not put pack documents into memory. Memory search fuses BM25 and vector scores in Python across every entry (`app/memory/search.py`). That is right for a few hundred facts and too slow for tens of thousands of chunks.

## Tickets

### KNW-001 — Pack store with full-text search on both databases

1. **Table.** `knowledge_chunks` with:
   - `chunk_id, pack, source_uri, source_title, chunk_no`;
   - `text, sha256, language, license, sensitivity`;
   - `ingested_at, source_modified_at`.

   Add `knowledge_sources` with one row per source file or URL, holding a status and the last error.
2. **Full-text index:**
   - SQLite: an FTS5 virtual table kept in sync by the store, not by triggers, which differ per dialect.
   - Postgres: a generated `tsvector` column with a GIN index.

   One `search(query, packs, limit)` function hides the dialect. This is the fifth dialect difference after the four in `CLAUDE.md`; cover it with tests on both backends.
3. **Ranking:**
   - full text returns up to 50 candidates;
   - if embeddings are available (`app/memory/embeddings.py`), re-rank by cosine similarity and fuse with Reciprocal Rank Fusion, reusing memory's helpers;
   - without embeddings, full-text order stands.
4. **Chunking:**
   - about 800 tokens per chunk, split on headings or paragraphs, with a small overlap;
   - code files split by top-level definitions;
   - identical chunks (same `sha256`) stored once.

**Acceptance:**
- Search tests on SQLite and Postgres: exact term, paraphrase (with embeddings), pack filtering, deduplication.
- Search over 50,000 chunks returns in under 300 ms on the dev laptop. Record the measured number.

### KNW-002 — Pack manifests and ingestion

Each pack is a YAML file in `knowledge/packs/<id>.yaml`:

```yaml
id: code
description: Dhruv's repositories -- architecture, decisions, plans, APIs
sensitivity: normal          # normal | private (private packs never reach external models)
sources:
  - path: ~/personal/dhruv-ai/docs
    include: ["**/*.md"]
  - path: ~/personal/Tennis-bet/crypto-signal-engine
    include: ["docs/**/*.md", "README.md", "**/*.py"]
    exclude: ["**/tests/**", "**/.venv/**", "**/data/**"]
refresh: daily
max_bytes: 200_000_000
```

Run it with `python -m app.knowledge.ingest --pack code [--dry-run]`. Ingestion must:

- refuse paths outside the manifest;
- skip `.env`, keys, certificates, `*.pem` and SQLite or dump files;
- run a secret scanner on every file, quarantining hits with a reason rather than indexing them;
- respect `max_bytes`;
- be incremental, re-indexing only changed files (by mtime and hash);
- report counts for added, updated, removed, skipped and quarantined;
- remove a source's chunks when the source is deleted.

**Acceptance:**
- Dry run lists exactly what would be indexed.
- Secret fixture files are quarantined.
- Re-running with no changes does no work.
- A deleted file disappears from search.

### KNW-003 — `knowledge.search` tool and chat rung

Add a tool `knowledge.search(query, pack?)` with capability READ, risk SAFE and policy READ. It is in-process, with no network. Results are chunks with source title, path or URL, and `ingested_at`.

**Wiring:**
- Add it to the `assistant`, `research` and `trading_research` agents.
- Add a ladder rung in `app/agent/prompts.py`: questions about Dhruv's projects, code and business areas search packs before general knowledge, and cite the source path.

**Privacy:** when a turn used a `private` pack, the chat run must not escalate to an external model with that context. If the only provider is external, answer with what the fast path has and say why.

**Acceptance:**
- A scripted-engine test cites a pack source.
- A test proves a private-pack turn does not reach `brain.escalate`.

### KNW-004 — First packs

| Pack | Sources | Owner input |
|---|---|---|
| `code` | This repo's `docs/` and source; `crypto-signal-engine` docs and source; other repos Dhruv lists | Repo list |
| `trading` | `crypto-signal-engine/docs/plans`, contracts, `docs/contracts/trading-v1` | None |
| `agency` | `agency/` module docs (`agency/docs`), templates, service and estimate templates; Dhruv's agency playbooks | Playbooks and process docs |
| `content` | Dhruv's content calendars, scripts, brand guidelines, published posts he wants as examples | Documents |
| `ecommerce` | Store SOPs, product and supplier notes, platform docs Dhruv relies on | Documents |
| `reference` | Offline Simple English Wikipedia (KNW-005) | Disk approval |

Packs with no supplied documents ship empty, with their manifest and a clear "no documents yet" answer. They are not filled with generated text.

### KNW-005 — Offline reference: Simple English Wikipedia

1. **Source.** `wikimedia/wikipedia`, configuration `20231101.simple`, from Hugging Face (about 240,000 articles, CC BY-SA 4.0). Record the snapshot date and licence on every chunk, and show attribution with citations.
2. **Disk gate.** Check free disk on the serving host first. The budget is 1–2 GB including the index (roadmap decision 5).
3. **Use.** `knowledge.lookup` remains first for people and roles because it is live. `knowledge.search(pack="reference")` serves offline and concept questions ("explain inflation", "what is the Rajya Sabha") when the network or Wikipedia is unavailable.
4. **Optional.** Hindi Wikipedia lead sections, only if Sprint 11's language evaluation shows a gap.

**Acceptance:**
- Ingestion is resumable.
- Search for "Rajya Sabha" returns the article with its licence line.
- With the network off, a concept question is answered from the reference pack and says so.

### KNW-006 — Refresh, health and visibility

1. **Scheduled refresh.** Re-ingest per pack's `refresh`, using the existing schedule module.
2. **Health.** `GET /api/v1/knowledge/packs` reports documents, chunks, last refresh, errors and quarantined counts.
3. **PWA panel.** A Knowledge panel under System lists packs and lets Dhruv re-run ingestion or remove a pack.

**Acceptance:**
- An API test covers the health payload.
- A refresh test confirms the job runs once per day and never overlaps itself.

## Out of scope

- Training or fine-tuning on pack contents.
- Indexing Dhruv's email, chats or personal files. That needs Sprint 07's private-data pipeline and review flow.
- Web pages as pack sources (that is search, Sprint 09), except an explicit URL allowlist reviewed per pack.
- A separate vector database. Revisit only if KNW-001's measured latency fails.

## Acceptance for the sprint

- "How does the crypto engine resolve a news event into an alert?" is answered from the `code` or `trading` pack, citing file paths.
- Agency, content and e-commerce questions cite Dhruv's documents, or say the pack has no documents yet.
- Secrets never enter a pack; a test fixture proves it.
- Private packs never reach an external model.
- Search passes on SQLite and Postgres, with measured latency recorded.

## Implementation kickoff

> Implement `docs/sprints/CURSOR-SPRINT-10-KNOWLEDGE-PACKS.md` after Sprint 08 BRN-001. Keep packs separate from memory; do not index into `memory_entries`. Build the dual-dialect full-text store first and run every storage test on SQLite and Postgres. Ingestion reads only manifest paths, quarantines secrets, and is incremental. Ask Dhruv for the agency, content and e-commerce documents and the repo list; ship those packs empty rather than generating content. Check host disk before downloading Simple English Wikipedia, and record licence and snapshot on every chunk. Private packs never go to an external model. Record new decisions in `docs/DECISIONS.md`.
