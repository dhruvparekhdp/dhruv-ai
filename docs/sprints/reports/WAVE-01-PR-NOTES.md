# Wave 01 PR notes — partial Sprint 50 / 51 / 56

**Branch:** `dev/marathon` · **Not merge-ready as “sprints complete”** — reviewable progress for later merge.

## Included

### Sprint 50 (partial)
- D-061 / D-062 / D-063 recorded
- BRN-A1 one context assembler
- BRN-A4 router no longer hard-refuses trading/coding/OS
- BRN-A2 pragmatic `verify_draft` + wire after chat ladder
- BRN-A7 `math.run` tool + assistant allowlist
- Deep model settings + escalate refuse when unset/capped
- Style hint for fragments/Hinglish in assembler

### Sprint 51 (partial)
- Owner history import runbook
- ChatGPT history extractor + CLI survey
- Claude history module (existing) + import CLI
- Fixtures + tests

### Sprint 56 (partial)
- backup.sh / restore.sh + round-trip test
- CI `test-postgres` job scaffold
- Local Postgres still **owner** (`brew install postgresql@16`)

### Planning docs (agency + own-AI)
- OWN-AI guide, ASSISTANT-CHAT-PLAN, UNDERSTANDING-AND-STYLE
- Agency automation plan, social catalog, sprints 50–70 docs
- WAVE-01 execution board

## Out of this PR / still TODO
- Full vault/graph (51), mail/social/agency code (52–70)
- Memory v2 columns, episodes.search tool, dataset recall (50 remainder)
- Postgres suite green locally + pool + restore drill evidence
- Nested `dhruv-ai/` clone ignored

## Owner after merge/review
1. Import chats per `OWNER-HISTORY-IMPORT.md`
2. Install Postgres 16 for dual-dialect CI locally
3. Continue Wave 01 remainder on follow-up PRs


## Follow-up commit (50→70 scaffolds)

Fixture-tested scaffolds for mail/social/agency/autonomy (52–55), media through e2e skeleton (58–70),
memory v2, episodes.search, vault.search. See WAVE-01-EXECUTION.md status table.
