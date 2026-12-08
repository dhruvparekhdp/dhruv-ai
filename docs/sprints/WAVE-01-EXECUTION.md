# Wave execution — Sprints 50 → 70 (scaffold + partial)

**Branch:** `sprint/wave-01-brain-import-ops` · **PR:** https://github.com/dhruvparekhdp/dhruv-ai/pull/65  
**Updated:** 8 Dec 2026

This is **not** “every ticket done to production depth.” It is code + fixture tests through Sprint 70 so review/merge can proceed while live OAuth, Postgres host, and golden e2e are finished later.

## Status by sprint

| Sprint | Depth | What’s in the branch |
|---|---|---|
| **50** Brain | **Strong partial** | Assembler D-061, verify_draft, math.run, deep settings, router A4, memory v2, episodes.search, style hint |
| **51** Vault/history | **Strong partial** | vault_documents + vault.search, ChatGPT/Claude import CLI + owner runbook |
| **52** Mail | **Scaffold** | Fixture mailbox + mail.* tools |
| **53** Social | **Scaffold** | Fixture adapters + social_accounts + feed/mentions/publish tools |
| **54** Agency ops | **Scaffold** | agency.overview/clients + marketing.yaml (no send/publish) |
| **55** Autonomy | **Scaffold** | standing_grants + halt + execute_with_grant stub |
| **56** Ops gate | **Partial** | backup/restore + CI Postgres job; local PG still [OWNER] |
| **57** Retrieval | Doc only | (measure later) |
| **58** Media | **Scaffold** | media store sha256 dedupe |
| **59** Lifecycle | **Scaffold** | expire/revoke/retract stub |
| **60** Deliverability | **Scaffold** | suppression + scorecard stub |
| **61** Trust | **Scaffold** | brand scope assert + fuzz |
| **62** UI/schema | **Minimal** | client industry/timezone migration 0006 |
| **63** CRM | **Scaffold** | lead_score |
| **64** Ads | **Scaffold** | fixture ads adapter |
| **65** Portal | **Scaffold** | portal HMAC tokens |
| **66** Brain↔agency | **Scaffold** | agency_context_pack |
| **67** Browser portals | **Scaffold** | playbook YAML loader |
| **68** Community | **Scaffold** | classify + strike ladder |
| **69** QA | **Scaffold** | content QA gate |
| **70** E2E harness | **Skeleton** | day-in-life fixture test |

## Tests

Wave modules: **60 passed** (fixture/unit/e2e skeleton). Full `make check` still recommended before merge.

## Owner next

1. Review/merge PR #65 when satisfied.
2. Import histories: [`OWNER-HISTORY-IMPORT.md`](OWNER-HISTORY-IMPORT.md).
3. `brew install postgresql@16` → run Postgres suite.
4. Follow-up PRs: live mail/social OAuth, full autonomy loop, golden 70-E1..E5, UI.

## Rule

No nested `dhruv-ai/` edits. No Co-Authored-By. Live platforms stay fixture/unavailable until credentials.
