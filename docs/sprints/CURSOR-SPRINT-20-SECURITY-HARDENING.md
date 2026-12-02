# Cursor Sprint 20 — Security Hardening

**Status:** Proposed, 1 Dec 2026 · **Run order:** 2nd (after Sprint 08)  
**Depends on:** Sprint 08 SKL-001 and SKL-002 merged  
**Estimate:** 5–7 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Close every remaining security finding from the 1 Dec skill audit and the external review (`~/Downloads/dhruv-ai-comprehensive-review.md`) before Jarvis gains more reach.

## Starting point (verified 1 Dec 2026)

| Finding | Status in code | Ticket |
|---|---|---|
| Local passcode page trusts `request.client.host` (`app/main.py` `_local_setup_client`) | **Confirmed in code.** Live nginx returns 404 for `/jarvis/local/passcode`, so it is not reachable today; protection depends on nginx config | SEC-02 |
| SSRF beyond `web.fetch`: `http.check`, watchers, provider endpoint save/test (`app/main.py` accepts any `https://` endpoint) | **Confirmed**; Sprint 08 SKL-002 covers only `web.fetch` | SEC-01 |
| Memory: `candidates(scope="")` returns every scope including all missions' scratch (`app/memory/store.py`) | **Confirmed** | SEC-03 |
| Telegram bot token in logs: URLs are built as `.../bot{token}/...` and the `httpx` logger is never quietened | **Likely**; verify with a captured-log test | SEC-04 |
| `extract_document` reads any host path | **Confirmed** (Sprint 08 audit) | SEC-05 |
| Provider-secret encryption key is generated if missing (`app/core/provider_secrets.py`), silently orphaning stored keys | **Confirmed** | SEC-06 |
| `Budget.max_depth` defined, never enforced | **Confirmed** | SEC-07 |
| Watcher `interval_seconds` stored, never used by the runner | **Confirmed** | SEC-08 |
| Hard-coded JWT secret fallback | **Not applicable**: no JWT code exists (1 Dec). Record as verified-not-applicable | SEC-10 |

## Tickets

### SEC-01 — One network guard for every outbound call

1. **Generalise the guard.** Generalise Sprint 08 SKL-002's guard into `app/core/netguard.py`, used by:
   - `web.fetch` and `http.check`;
   - the watcher runner;
   - provider endpoint save **and** test (`/api/v1/settings/providers`, `/test`);
   - `AdapterClient` (trading, world, DocAI).
2. **Rules:**
   - only http and https;
   - DNS resolved once and the connection pinned to that address;
   - refuse loopback, private, link-local, CGNAT (`100.64.0.0/10`), metadata, multicast and IPv6 ULA ranges;
   - re-check every redirect hop (at most 5).
3. **Owner-approved exceptions only.** An explicit allowlist in config for owner-configured private endpoints: the Lenovo Ollama and SearXNG on the tailnet. Each entry is host plus port, and is logged at startup.

**Acceptance:**
- One parametrised test per caller, covering a private IP, a redirect to a private IP, DNS rebinding and an allowlisted tailnet host.
- No caller bypasses the guard. A test greps for `httpx.AsyncClient(` outside the guard and the adapter client.

### SEC-02 — Local passcode page cannot be reached through a proxy

Serve `/local/passcode` only when **all** of these hold:
- the peer is loopback;
- no `X-Forwarded-For`, `Forwarded` or `X-Real-IP` header is present;
- either no passcode exists yet, or `JARVIS_LOCAL_RESET=1` is set in the environment.

Otherwise return 404. Record the rule as a decision.

**Acceptance:** tests for a forwarded header, an existing passcode without the flag, and first setup. The existing auth tests stay green.

### SEC-03 — Memory scope isolation

1. **No implicit "all".** `candidates()` and `search()` require an explicit scope list. There is no default meaning "all".
2. **Missions.** Mission agents get their own `mission` scope plus scopes explicitly granted in the agent YAML (new `memory_scopes:` field; default `[mission]`).
3. **Chat.** Chat gets `user` and `project` and never `mission`.
4. **Tool.** The `memory.search` tool's "omit to search every scope" wording is removed.

**Acceptance:**
- A mission cannot read another mission's scratch.
- Chat cannot read mission scratch.
- The `memory` agent with `memory_scopes: [user, project, mission]` works as before.

### SEC-04 — Secrets never reach logs

1. Set the `httpx` and `httpcore` loggers to WARNING.
2. Add a logging filter, installed in `app/core/structured_log.py`, that redacts:
   - `bot<digits>:<token>`;
   - `Bearer …`;
   - `api_key=…`;
   - `postgres(ql)://user:pass@`;
   - any configured provider key value.

**Acceptance:** captured-log tests for a Telegram send, a provider error with the key in the URL, and a database error with credentials.

### SEC-05 — `extract_document` jailed to an upload directory

The tool accepts only paths under `JARVIS_UPLOAD_DIR` (default `/var/lib/jarvis/uploads`), resolved without following symlinks out. Anything else is refused. Sprint 17 replaces the tool's backend; the jail stays.

**Acceptance:** tests for `/etc/passwd`, `../`, a symlink escape, and a valid file.

### SEC-06 — Encryption key durability

1. **Never regenerate silently.** If stored provider rows exist and the key is missing, do not generate a new key. `/ready` reports `provider_keys: unreadable`, and provider settings say "key file missing: restore it from backup".
2. **Location.** The key path is configurable (`JARVIS_SECRETS_KEY_PATH`), and the setup docs say to back it up separately from the database.

**Acceptance:** test with rows present and the key absent: no regeneration, clear status.

### SEC-07 — Enforce mission depth; remove dead approval code

1. Follow-up task requests beyond `Budget.max_depth` are refused with a recorded reason (invariant 1 support).
2. Remove `ApprovalRequired` from `app/agents/runner.py` if it is still unused, or wire it.

**Acceptance:** a scripted mission requesting depth 4 with `max_depth=3` is refused and reported.

### SEC-08 — Watchers honour their interval

The runner checks a watcher only when `now - last_checked >= interval_seconds`.

**Acceptance:** tests with two ticks inside the interval (one check) and after it (two checks).

### SEC-09 — Security regression suite

Move security tests into `tests/security/`: shell, paths, SSRF, logs, scopes, auth, local passcode. Add a `security-regression` marker run in CI. Update `docs/architecture/permission-matrix.md` with every tool added since it was written, including `devices.status`, `knowledge.lookup`, the escalation tools, `news.world` and `python.run` when they exist.

**Acceptance:** the matrix lists every registered tool. A test fails when a registered tool is missing from the matrix.

### SEC-10 — Review closure record

Add `docs/audit/EXTERNAL-REVIEW-CLOSURE.md`: each finding from the external review, its status (fixed / verified not applicable / moved to sprint X), and the test or commit.

### SEC-11 — Repository hygiene

1. Check `.gitignore` covers `nodes/**/node.json`, `*.db`, `data/`, `tmp/`, `output/`, `*.zip` and `.env*` (except `.env.example`).
2. Run gitleaks on full history.
3. `pip-audit` must be clean or carry documented exceptions.

## Out of scope

- Node shell and path safety (Sprint 08 SKL-001).
- The CI/CD pipeline (Sprint 21).
- IMDSv2 on the instance (an owner step in Sprint 21).

## Done when

- Every row in the starting-point table is closed with a test or a recorded reason.
- `tests/security/` runs in CI.
- The permission matrix matches the registry.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-20-SECURITY-HARDENING.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Confirm Sprint 08 SKL-001/002 are merged first. Reproduce each finding as a failing test before fixing it; if a finding is already fixed or does not apply, record that with evidence in `docs/audit/EXTERNAL-REVIEW-CLOSURE.md`. Keep one network guard for every outbound caller. Do not deploy.
