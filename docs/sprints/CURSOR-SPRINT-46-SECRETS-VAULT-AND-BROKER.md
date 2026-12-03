# Cursor Sprint 46 — Secrets Vault, Key Broker & Node Secret Injection

**Status:** Proposed, 2 Dec 2026  
**Depends on:** `dev/marathon` (Sprint 20 `provider_secrets`, Sprint 40 `permission_policy`, Sprint 45 `app/vault/`)  
**Estimate:** 6–8 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Source specs:** `docs/sprints/CURSOR-SPRINT-45-SECOND-BRAIN-VAULT-AND-MEMORY.md` (Out of Scope follow-on), `docs/ROADMAP.md` (Phase 3.5 Secrets across nodes)  
**Purpose:** Replace ad-hoc `.env` copying across nodes with a governed, encrypted Secrets Vault & Key Broker, key rotation, lease-scoped secret delivery to enrolled nodes, and full audit logging — without ever exposing plaintext secrets to LLMs or logs.

---

## Tickets

### SEC-V01 — Encrypted Secrets Vault Store (`secret_entries`, `secret_leases`)
1. Create `app/secrets/store.py` (dual-dialect SQLite + Postgres 16) using `app/core/provider_secrets.py` Fernet encryption (`JARVIS_SECRET_KEY` env var primary, key file fallback):
   - `secret_entries`: `secret_id`, `name`, `scope` (`server | node | project`), `project_id`, `ciphertext`, `key_version`, `rotation_days`, `last_rotated_at`, `created_at`, `updated_at`.
   - `secret_leases`: `lease_id`, `secret_id`, `node_id`, `granted_at`, `expires_at`, `revoked_at`.
2. Never return `ciphertext` or decrypted values from list/metadata APIs; only `secret_id`, `name`, `scope`, `key_version`, `last_rotated_at`.
3. Register `secret_entries` and `secret_leases` in `app/privacy/inventory.py` and `app/core/redact.py` so any active secret value is dynamically registered with the log redactor.

**Acceptance:** CRUD + metadata-only listing + dynamic log redaction tests pass on SQLite and Postgres 16.

### SEC-V02 — Key Rotation & Re-Encryption (`rotate_master_key`, `rotate_secret`)
1. Support `JARVIS_SECRET_KEY_PREVIOUS` alongside `JARVIS_SECRET_KEY` using `cryptography.fernet.MultiFernet` so existing rows decrypt during rotation and re-encrypt to the newest `key_version`.
2. Add `POST /api/v1/secrets/{secret_id}/rotate` (requires step-up / approval) and `scripts/rotate_vault_key.py` CLI for offline master-key rotation with dry-run mode.

**Acceptance:** Rotating master key re-encrypts all rows without data loss; missing key with stored rows fails closed as `unreadable`.

### SEC-V03 — Node Secret Injection (No `.env` Copying)
1. Add `POST /api/v1/secrets/{secret_id}/lease` (governed by `PolicyLevel.DANGEROUS` / approval required) to issue a time-bounded lease to an enrolled node over `/ws/node` (never over plaintext logs or mission memory).
2. In `nodes/pc/agent.py`, receive leased secrets in memory only (or `systemd` `LoadCredential` / `age`-encrypted runtime tmpfs path with `0600` permissions on Linux), and wipe on lease expiry or node shutdown.
3. Add `POST /api/v1/secrets/leases/{lease_id}/revoke` and integrate with Fleet Kill Switch (`FLT-02`) to revoke all active secret leases immediately.

**Acceptance:** Unit + e2e node test verifies leased secret is delivered in-memory/0600, never logged, and wiped on kill switch or expiry.

### SEC-V04 — LLM & Tool Boundary Secret Isolation
1. Ensure no `@tool` or `app/brain/context.py` can read `secret_entries` values; agents can only request `secret.list_names()` (`READ`, `SAFE`) and `secret.request_lease(secret_id, node_id)` (always parks for human approval).
2. Add negative tests confirming `app/memory/secrets.py` + `app/core/redact.py` block any leaked secret value from prompt trajectories and vault ingestion.

**Acceptance:** Negative security tests prove LLMs cannot read raw secret values and trajectories never persist them.

---

## Done when

- `make check` and Postgres 16 suite pass with zero skipped assertions.
- `docs/sprints/reports/SPRINT-46-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/DECISIONS.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-46-SECRETS-VAULT-AND-BROKER.md in full.
Implement SEC-V01 through SEC-V04 with failing tests first, one commit per ticket, on SQLite and Postgres 16. Run make check and write docs/sprints/reports/SPRINT-46-REPORT.md.
```
