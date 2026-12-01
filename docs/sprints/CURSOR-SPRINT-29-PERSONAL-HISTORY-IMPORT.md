# Cursor Sprint 29 — Personal History Import (ChatGPT and Claude exports)

**Status:** Proposed, 1 Dec 2026 · **Run order:** 23rd  
**Depends on:** Sprint 28 (privacy, sensitive categories, delete everywhere) and Sprint 13 (memory candidates review) merged  
**Estimate:** 6–8 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Source:** Sprint 07 Stage 5 and its "Claude export ingestion" rules  
**Purpose:** Years of Dhruv's conversations with ChatGPT and Claude hold his projects, decisions and preferences. Import them safely so Jarvis starts with real continuity:
- as **reviewable candidates**, never as automatic facts;
- with the assistant's past answers treated as claims, not truth.

## Starting point (verified 1 Dec 2026)

- **No importer exists.** `scripts/import_context_dataset.py` imports a small reviewed JSONL set (`data/dhruv-ai-conversation-lab/`) into memory.
- **Sprint 07's rules apply:**
  - raw archives stay private and outside Git and providers;
  - resource limits on archives;
  - user statements kept separate from assistant claims;
  - review before acceptance.

## Tickets

### IMP-01 — Safe archive intake

`POST /api/v1/imports` accepts a ChatGPT (`conversations.json` in a zip) or Claude export:
- stored in a private quarantine directory, never in Git, never sent to a provider;
- limits: 2 GB uncompressed, 50,000 files, no path traversal, no symlinks, parser timeouts;
- a metadata summary first: conversation count, date range, size.

**Acceptance:**
- Zip-bomb, traversal and symlink fixtures are refused.
- The summary is shown before any parsing.

### IMP-02 — Normalise

Parse into `imported_messages`: source, conversation ID, title, timestamp, role (`user` / `assistant`), text, attachment references. Deduplicate by content hash. Detect secrets (API keys, passwords, tokens) and **quarantine those messages**. Tag sensitive categories (Sprint 28 PRV-07).

**Acceptance:** fixtures for both export formats; secret detection tests; role preservation.

### IMP-03 — Candidate extraction (local first)

Extract candidate facts, preferences, decisions and project details **from user-authored messages only**. Assistant messages may only support a candidate, never originate one.

Extraction runs on the Lenovo's local model when available (Sprint 23), because this is private history. A `public-only` provider is never used. A `private-ok` hosted provider is used only with Dhruv's explicit opt-in per import.

Each candidate has source message IDs, date, confidence and category. Sensitive categories are never extracted (brain plan rule).

**Acceptance:**
- Extraction from fixtures produces sourced candidates.
- Assistant-only claims produce none.
- A routing test proves no `public-only` provider is called.

### IMP-04 — Review at scale

The review queue (Sprint 13 / Sprint 22 UI-11) gains:
- grouping by topic and project;
- bulk accept or reject per group;
- "show source";
- conflict detection, where a candidate contradicts an accepted fact, shown side by side.

**Acceptance:** UI and API tests; a conflict case is shown, not auto-resolved.

### IMP-05 — Episodes from history

Optionally build monthly episodes from imported conversations: summaries with source links, marked `imported`. These make "what was I working on in March?" answerable.

**Acceptance:** monthly episodes created idempotently, with sources.

### IMP-06 — Writing-style examples (consented)

With per-import consent, Dhruv's own messages become style examples for the persona (a few retrieved per turn, Sprint 12) and Sprint 11's training-candidate pool. Never evaluation holdout.

**Acceptance:** export refuses without consent; examples carry their source IDs.

### IMP-07 — Delete an import

One action removes the archive, its messages, candidates, episodes and examples (Sprint 28 cascade).

**Acceptance:** cascade test.

## Out of scope

- Importing other people's data.
- Automatic acceptance.
- Training a model on the import.

## Done when

A real export is imported safely, Dhruv reviews grouped candidates, accepted facts improve answers with sources, and the whole import can be deleted in one action.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-29-PERSONAL-HISTORY-IMPORT.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. The raw archive never leaves the server and never enters Git. Only user-authored messages originate candidates. Nothing is accepted automatically. Prefer the local model; never use a `public-only` provider for this data.
