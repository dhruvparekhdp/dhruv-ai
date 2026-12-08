# Cursor Sprint 57 — Retrieval Quality, Memory Hygiene, Knowledge Freshness

**Status:** Proposed, 6 Dec 2026 · **Run order:** after Sprints 50–51 (uses their memory v2 and vault)  
**Depends on:** Sprint 50 (memory categories/disputes), Sprint 51 (vault, dataset recall)  
**Estimate:** 7–10 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Why it exists:** Sprint 50/51 make recall *possible*; nothing makes recall *measurable*. "The
brain is ready" must become a number: does the right fact get retrieved, how often does a wrong
one, and is Dhruv's knowledge staying current? This is also the sprint that turns the telemetry
flywheel into an actual improvement loop instead of an archive.

## Tickets

### RQ-01 — Recall@k harness
1. `app/evals/retrieval.py`: a fixture corpus builder (N synthetic + M real reviewed memories/vault docs/dataset chunks with known relevance per query) and a runner that scores:
   - **recall@k** for k=3,5,8 (did the right entry appear),
   - **precision poisoning** (how many clearly-irrelevant entries got in),
   - **method breakdown** (semantic-only wins vs keyword-only wins vs fused wins),
   - latency p50/p95 per search.
2. Runs in CI on fixtures (no network, no model calls) so regressions in the fusion path are caught like any other test.
3. A monthly snapshot job scores the *real* store (opt-in, output to the report — never a CI gate on live data).

**Acceptance:** baseline numbers recorded in the sprint report; a deliberately degraded embedder (zeros) shows the keyword-only fallback still retrieves ≥ baseline-1; harness runs in CI.

### RQ-02 — Context-inclusion scoring
1. Extend the Sprint 50 assembler with a measured hit-rate: when a turn's reply cites memory/dataset/vault evidence (evidence IDs from BRN-A3), record which source kinds contributed. Aggregate per week: `turns_with_evidence / factual_turns` and per-source-kind contribution.
2. This is the "is retrieval pulling its weight" number shown under Insights later.

**Acceptance:** the aggregation is computed from trajectories in Python (no model); a scripted week of turns yields the expected breakdown.

### RQ-03 — Memory hygiene: dedup, staleness, pollution controls
1. **Dedup on write:** near-duplicate writes (same normalised key + high vector similarity to the current row) update in place instead of adding a row; a `merge_count` is kept. The dispute path (Sprint 50) still fires on *contradiction*, not similarity.
2. **Staleness signals:** `observed_at` vs `recorded_at` separated — "Dhruv is in Pune" recorded in March and re-observed in November is re-confirmed, not treated as 8 months stale on retrieval.
3. **Pollution drill:** a planted wrong fact (accepted through the normal review flow in a fixture) must be findable, correctable, and must show its full provenance chain including every answer that cited it (audit extension: `cited_by_trajectory_ids`, capped list).
4. Periodic `memory.audit` report: counts per scope/category, oldest unreviewed candidate, disputed pairs, entries never retrieved in 90 days (candidates for owner pruning).

**Acceptance:** drills pass on both databases; the audit report endpoint exists; a corrected fact's history remains fully inspectable (invariant 6).

### RQ-04 — Knowledge freshness loop
1. Schedule job `knowledge-digest` (weekly, IST): for each domain in a configurable list (`config/domains.yaml`: code, agency, content, ecommerce, trading, geopolitics), pull top items via `web.search`/`web.fetch` (approval-gated as today), the world feed, and Dhruv-marked sources; propose 3–10 vault notes (`00-Inbox/`, `status=draft`, `source_type=web`, with URLs and fetch dates).
2. Nothing auto-accepts: notes join the vault as drafts; the owner accepts/moves them. Accepted notes re-index (Sprint 51 sync) and become citable.
3. Freshness stamping: every pack/vault answer carries `as_of` per source; a source older than its domain's threshold is labelled stale in replies.

**Acceptance:** a scripted digest produces sourced draft notes with URLs and dates; an accepted note is retrievable and cited with its `as_of`; two runs in one week do not duplicate notes.

### RQ-05 — "Ready" gate for the brain (definition, not vibes)
Write `docs/brain/READINESS-GATE.md`, then enforce what is enforceable in code:
1. Retrieval: recall@5 ≥ target on the fixture corpus (start 0.7; raise later).
2. Verification: unsupported-claim rate on the brain eval suite = 0.
3. Memory: every accepted fact traceable to a source; zero secrets stored (existing tests).
4. Continuity: episode recall cases pass; one-thread-across-clients test passes.
5. Honesty: zero invented citations across the eval run (Sprint 11 harness, when it runs).

The gate is re-run after every brain-touching sprint; failing it blocks merging that sprint's brain changes.

**Acceptance:** the gate doc exists, the checkable items run as one pytest mark (`pytest -m brain_gate`), and CI includes it.

## Out of scope
- The Insights UI rendering (Sprint 22).
- Fine-tuning (Sprint 11 gate only).

## Done when
- Retrieval quality has a baseline number, memory pollution has a drill, Dhruv's domains get a weekly sourced digest, and "brain ready" is a checklist that CI can fail.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-57-RETRIEVAL-QUALITY.md in full.
First report: branch, HEAD, git status. Never edit the nested dhruv-ai/ clone.
Implement RQ-01..RQ-05, failing test first, one commit per ticket, both databases. The recall harness must run offline in CI. Write docs/brain/READINESS-GATE.md. Open an unmerged PR to main.
```
