# Cursor Sprint 04 — Hardening, Integration Wiring & Code Health

> **Split per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026: security → Sprint 08; recovery → O-4; `main.py` split → O-7; briefing → Sprint 13.**

**Status:** Ready for Cursor planning/implementation  
**Snapshot:** 28 Nov 2026  
**Estimated effort:** 12–16 engineering days  
**Goal:** Close all critical security vulnerabilities, wire up orphaned subsystems, remove stale Phase 1 blocks, fix event loop blocking, and clean up multi-AI development drift — without touching login/passcode flows (deferred to next week).

## Sprint outcome

Jarvis has no known unauthenticated code execution paths, SSRF vectors, or cross-scope memory leaks. The Telegram bot stops refusing trading/OS queries. Crashed missions actually resume on restart. Alerts fire on schedule. The codebase is cleaner: `app/main.py` is decomposed, circuit breakers persist across calls, duplicate utilities are consolidated, and stray directories are removed. The Wear OS app is unaffected (already in separate development).

Work on a dedicated branch. Preserve all existing user edits and untracked files. Do not deploy, merge, or modify login/passcode/auth_store flows — those are explicitly deferred.

---

## Workstream A — Node shell injection & dispatch bypass (priority 0, days 1–2)

### A1. Remove `shell=True` from `nodes/pc/agent.py`

**File:** `nodes/pc/agent.py` lines 173–196

**Current problem:** `shell_exec` checks only `command.split()[0]` against the allowlist (line 177), then passes the full string to `subprocess.run(command, shell=True)` (line 183–184). Shell metacharacters (`;`, `&&`, `|`, `$()`, backticks) bypass the allowlist trivially. Additionally, `--allow` defaults to `[]` which means "allow anything" (line 342–344).

**Changes required:**
1. Replace `shell=True` with `shell=False`. Parse the command into an argument list using `shlex.split(command)` instead of passing a raw string.
2. Validate **every** token in the parsed argument list against the allowlist — not just `head[0]`. Reject if any token contains shell metacharacters (`;`, `&`, `|`, `$`, `` ` ``, `(`, `)`, `>`, `<`, `\n`).
3. Change the `--allow` default from `[]` to require at least one entry. If `--allow` is empty, refuse all shell commands and log a warning. Remove the comment "Empty means allow anything".
4. Cap `timeout` to a maximum of 300 seconds. Add `timeout = min(timeout, 300)` before `subprocess.run`.
5. In `fs_read` (line 150), avoid reading the entire file into memory before truncating: use `file.open("rb")` and `f.read(max_bytes)` instead of `target.read_bytes()[:max_bytes]`.

### A2. Gate `/api/v1/nodes/dispatch` through permission policy

**File:** `app/main.py` lines 1378–1410

**Current problem:** `dispatch_to_node` bypasses `check_permission()` and `execute_tool()` entirely. The docstring says "No approval gate here, deliberately" but this violates Invariant 3 (dangerous tools require approval). Any session token holder (XSS, stolen browser token) can run `shell.exec` or `fs.delete` with zero checks.

**Changes required:**
1. Route `dispatch_to_node` through the existing permission check. Import and call `tool_registry.check_permission()` with the tool's capability, risk, and policy level.
2. For `PolicyLevel.DANGEROUS` tools (like `shell.exec`), require the same approval flow as agent-dispatched tools — or at minimum, validate `req.arguments` against `tool.parameters` JSON schema.
3. For `PolicyLevel.EXTERNAL` and lower tools (`fs.list`, `fs.read`, `system.stats`), direct dispatch remains acceptable since the user is making the call.
4. Validate `req.arguments` against the tool's declared `parameters` JSON schema before dispatch. Reject malformed arguments with 422.
5. Update the docstring to reflect the new policy.

### A3. Tests for Workstream A

Add to `tests/test_nodes.py` and/or a new `tests/test_dispatch_security.py`:

- **Shell metacharacter injection tests:**
  - `printf safe; touch /tmp/x` — second command must not execute
  - `ls && rm -rf /` — `&&` must be rejected
  - `echo $(whoami)` — command substitution must be rejected
  - `ls | cat /etc/passwd` — pipe must be rejected
  - `` echo `id` `` — backtick must be rejected
- **Empty allowlist test:** Confirm `shell_exec` raises `ToolError` when allowlist is empty
- **Dispatch permission test:** Confirm `POST /api/v1/nodes/dispatch` with `tool=shell.exec` returns 403 or requires approval
- **Dispatch schema validation test:** Confirm malformed `arguments` are rejected with 422
- **Existing tests must still pass** — the path-jail traversal and node enrolment tests are unaffected

---

## Workstream B — SSRF protection (priority 0, days 2–3)

### B1. Create a shared SSRF guard module

**New file:** `app/core/ssrf_guard.py`

Create a reusable async function that validates a URL is safe to fetch:

```python
import ipaddress, socket
from urllib.parse import urlparse

BLOCKED_RANGES = [
    ipaddress.ip_network("127.0.0.0/8"),        # loopback
    ipaddress.ip_network("10.0.0.0/8"),          # RFC1918
    ipaddress.ip_network("172.16.0.0/12"),       # RFC1918
    ipaddress.ip_network("192.168.0.0/16"),      # RFC1918
    ipaddress.ip_network("169.254.0.0/16"),      # link-local / AWS IMDS
    ipaddress.ip_network("::1/128"),             # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),            # IPv6 private
    ipaddress.ip_network("fe80::/10"),           # IPv6 link-local
]

async def validate_url(url: str) -> None:
    """Raise ToolError if URL resolves to a blocked IP range."""
```

### B2. Apply SSRF guard to `web.fetch`

**File:** `app/tools/cloud/web.py` lines 54–77

Add `await validate_url(url)` before the `httpx.AsyncClient` call (after the scheme check on line 55–56). Also set `follow_redirects=False` or validate each redirect target.

### B3. Apply SSRF guard to `watchers/runner.py`

**File:** `app/watchers/runner.py` lines 29–51

Add `await validate_url(url)` in `check_one` before the httpx call (line 34).

### B4. Apply SSRF guard to `http.check`

**File:** `app/tools/cloud/http_check.py` lines 52–74

Add `await validate_url(url)` before the httpx call (line 58).

### B5. Fix provider endpoint SSRF bypass

**Files:** `app/main.py` line 584 and `app/core/provider_secrets.py` line 113

**Current problem:** `endpoint.startswith("http://127.0.0.1")` is bypassed by `http://127.0.0.1.attacker.com`. Replace string prefix checks with proper `urlparse()` validation:

```python
from urllib.parse import urlparse
parsed = urlparse(endpoint)
if parsed.scheme == "https":
    pass  # ok
elif parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1"):
    pass  # local dev ok
else:
    raise ValueError("Provider endpoint must use HTTPS (or local loopback).")
```

Apply this in both `test_provider_key` (main.py:584) and `provider_secrets.save` (provider_secrets.py:113).

### B6. Jail OCR file paths

**File:** `app/tools/cloud/ocr.py` lines 69–86

**Current problem:** `extract_document` accepts any filesystem path with no root jail. Unlike `fs.*` tools which are path-jailed on nodes, OCR runs in-process on the host.

Add an allowed-roots check. Restrict `path` to configured safe directories. At minimum, block paths containing `..`, and reject files in sensitive directories (`~/.ssh`, `~/.jarvis`, `.env`, `*.db`).

### B7. Tests for Workstream B

- Test `validate_url` rejects `127.0.0.1`, `10.x`, `172.16.x`, `192.168.x`, `169.254.169.254`, `::1`
- Test `validate_url` rejects `http://127.0.0.1.attacker.com`
- Test `web.fetch` with a loopback URL raises `ToolError`
- Test `provider_secrets.save` rejects `http://127.0.0.1.evil.com/v1`
- Test `extract_document` rejects paths like `/etc/passwd`, `~/.ssh/id_rsa`, `../../.env`
- Test watchers `check_one` rejects private IPs

---

## Workstream C — Mission recovery & alerts wiring (priority 1, days 4–5)

### C1. Actually resume reconciled missions on boot

**File:** `app/main.py` lines 166–173

**Current problem:** `reconcile_orphaned_tasks()` resets stalled tasks to `READY` and missions to `RUNNING`, but `scheduler.start(mission_id)` is never called. Missions sit idle forever.

**Changes required:**
After line 173, iterate over the reconciled missions and call `scheduler.start(mission_id)` for each one.

Also modify `reconcile_orphaned_tasks()` in `app/missions/store.py` (line 626–672) to return the list of `mission_id`s, not just counts. Fix the lease-window gap: at startup, ALL RUNNING tasks are orphaned regardless of lease expiry since all in-memory runners died. Remove the `if lease is None or lease <= now_dt:` guard on line 650.

### C2. Handle `NEEDS_APPROVAL` missions on restart

**File:** `app/missions/store.py` lines 659–672

Add recovery for `NEEDS_APPROVAL` status: query missions in `NEEDS_APPROVAL`, check if their pending approval has been decided, and either resume or cancel them. Also in `app/main.py` around line 992–1000 (`decide_approval`), after deciding, call `scheduler.start(mission_id)` to wake the mission.

### C3. Wire alerts pipeline to schedule jobs

**File:** `app/schedule/jobs.py` (24 lines)

**Current problem:** `app/alerts/rules.py` (`evaluate`), `app/alerts/store.py` (`file_alerts`), and `app/alerts/briefing.py` are fully implemented and tested but **nothing in the running app calls them**. The alert inbox is always empty.

**Changes required:**
1. Add `run_alert_evaluation` job that calls trading adapters → `evaluate()` → `file_alerts()` → Telegram notification
2. Add `run_daily_briefing` job that checks `briefing_due()` and generates/persists the briefing
3. Register both in `app/main.py` lifespan:
   ```python
   schedule_runner.register("alerts", schedule_jobs.run_alert_evaluation)
   schedule_runner.register("briefing", schedule_jobs.run_daily_briefing)
   ```

### C4. Fix `run_watcher_job` silent exception swallowing

**File:** `app/schedule/jobs.py` line 21

Replace `except Exception: pass` with `except Exception: log.warning("failed to send watcher alert via Telegram", exc_info=True)`.

### C5. Fix watcher `interval_seconds` being ignored

**File:** `app/watchers/runner.py` lines 54–71

Add a last-checked timestamp comparison so watchers respect their configured interval rather than running every 60s tick.

### C6. Tests for Workstream C

- Test that `reconcile_orphaned_tasks` returns mission IDs
- Test that boot recovery calls `scheduler.start()` for reconciled missions
- Test that `NEEDS_APPROVAL` missions with decided approvals resume on boot
- Test that `run_alert_evaluation` calls `evaluate()` and `file_alerts()`
- Test that `run_watcher_job` logs exceptions instead of swallowing them

---

## Workstream D — Remove Phase 1 refusal & fix event loop blocking (priority 1, days 5–6)

### D1. Update `is_supported()` to reflect actual capabilities

**File:** `app/agent/router.py` lines 83–90

**Current:** `return intent == PERSONAL_CHAT` — rejects everything except personal chat.

**Change to:** `return intent in INTENTS` — all four intents are now supported since trading tools, agents, and missions are built.

### D2. Update `BASE_SYSTEM_PROMPT`

**File:** `app/agent/prompts.py` lines 33–45

Replace the Phase 1 prompt with an accurate description of current capabilities:

```python
BASE_SYSTEM_PROMPT = """You are Jarvis, a personal AI assistant running as a \
private service for a single user.

You have tools for read-only trading analytics (crypto and NSE portfolios, \
signals, positions, and P&L), memory storage and retrieval, to-do management, \
web page fetching, and node fleet operations (file system, shell commands, \
system stats) on connected machines.

You do NOT have tools for live order execution, code editing, or write-access \
to trading systems. If asked to do any of those, say plainly that the \
subsystem is not wired up yet.

Style:
- Warm, direct, and brief. Two or three sentences unless more is genuinely useful.
- Talk like a person, not a wellness pamphlet. No forced positivity.
- Never open with "As an AI".
"""
```

### D3. Update `_UNSUPPORTED_NOTE` and orchestrator

**File:** `app/agent/orchestrator.py` lines 30–35

Since `is_supported()` now returns `True` for all intents, `_UNSUPPORTED_NOTE` will no longer be appended. Keep it for future use but update text to be generic.

### D4. Fix `greeting_for()` UTC hardcoding

**File:** `app/agent/prompts.py` lines 62–70

Accept an optional timezone parameter and default to IST (`Asia/Kolkata`) since this is a single-user system. Remove the "once timezone handling lands in Phase 2" comment.

### D5. Fix blocking LLM call on the event loop

**File:** `app/agent/orchestrator.py` line 95

**Current problem:** `self.engines.complete(...)` is synchronous, executed directly in `async def run_turn()`. A slow LLM response (60–120s) freezes everything.

**Fix:** Wrap in `asyncio.to_thread()` matching how `AgentRunner` does it in `app/agents/runner.py:161`:

```python
result = await asyncio.to_thread(
    self.engines.complete,
    intent=intent,
    system_prompt=effective_prompt,
    user_prompt=user_prompt,
)
```

### D6. Tests for Workstream D

- Test `is_supported("QUANT_TRADING")` returns `True`
- Test `is_supported("OS_AUTOMATION")` returns `True`
- Test `BASE_SYSTEM_PROMPT` does NOT contain "Phase 1" or "not yet have tools"
- Existing chat tests must still pass

---

## Workstream E — Code quality & integration fixes (priority 2, days 7–10)

### E1. Singleton adapter clients (fix circuit breaker)

**File:** `app/tools/cloud/trading.py` lines 50–57

**Current problem:** `_resolve()` calls `factory(base_url)` on every tool invocation, creating a new `AdapterClient` with a fresh `CircuitBreaker`. The circuit can never trip OPEN.

**Fix:** Cache the adapter instance per engine key. Add a `clear_cache()` for tests. Apply same pattern to `app/tools/cloud/ocr.py` `_current()`.

### E2. Register adapters in the adapter registry

**File:** `app/main.py` lifespan

Currently nothing calls `adapter_registry.register()`, so `GET /api/v1/adapters/health` always returns `{"count": 0}`. After init, register available trading and OCR adapters.

### E3. Split `app/main.py` into focused modules

**File:** `app/main.py` (1,619 lines)

Decompose into:
- `app/routes/auth.py` — login, logout, passcode routes
- `app/routes/settings.py` — provider settings routes
- `app/routes/missions.py` — mission CRUD and dispatch
- `app/routes/memory.py` — memory CRUD and search
- `app/routes/fleet.py` — node management and dispatch
- `app/routes/todos.py` — todo and work task routes
- `app/routes/devices.py` — device check-in
- `app/routes/analytics.py` — telemetry, usage, dataset
- `app/middleware.py` — CORS, auth gate, security headers, request guard
- `app/lifespan.py` — lifespan context manager, boot sequence

Each route module uses `APIRouter` (like `agency/router.py`). `app/main.py` becomes ~100 lines.

### E4. Consolidate duplicated utilities

1. **`_now()` and `_parse_ts()`** — reimplemented in ~10 modules. Create `app/core/time_utils.py` with shared `utc_now_iso()` and `parse_iso()`. Replace all local copies.

2. **HTTP health check** — duplicated between `app/tools/cloud/http_check.py` and `app/watchers/runner.py`. Extract shared `_evaluate()` into `app/core/http_utils.py`.

3. **Secret pattern detection** — 3 implementations in `app/core/redact.py`, `app/memory/secrets.py`, `agency/secrets.py`. Add `private_key` to `redact.py`. Add provider prefixes (`sk-`, `ghp_`, `AKIA`, `eyJ`) from `agency/secrets.py` to `memory/secrets.py`.

### E5. Add `agency` to linting and type-checking scope

**File:** `pyproject.toml` lines 9 and 43

Add `"agency"` to `[tool.ruff] src` and `[tool.mypy] files`. Update baselines.

### E6. Tests for Workstream E

- Test circuit breaker state persists across multiple `_resolve()` calls
- Test `adapter_registry` returns non-zero count after boot
- Verify all existing endpoints still work after main.py split

---

## Workstream F — Infrastructure & hygiene (priority 2, days 10–12)

### F1. Fix `pytest.ini` to avoid nested clone collision

**File:** `pytest.ini`

Add `testpaths = tests` and `norecursedirs = dhruv-ai .venv .git __pycache__`.

### F2. Update `.env.example` with missing variables

Add: `JARVIS_SECRET_KEY_FILE`, `JARVIS_SECRET_KEY`, `CRYPTO_ENGINE_BASE_URL`, `CRYPTO_ENGINE_BEARER_TOKEN`, `NSE_ENGINE_BASE_URL`, `NSE_ENGINE_BEARER_TOKEN`, `OCR_API_TOKEN`, `JARVIS_PORT`, `JARVIS_SESSION_TTL_SECONDS`, `JARVIS_LOGIN_MAX_FAILURES`, `JARVIS_LOGIN_BACKOFF_SECONDS`, `JARVIS_LOGIN_BACKOFF_MAX_SECONDS`, `JARVIS_MAX_BODY_BYTES`, `JARVIS_MISSION_RATE_LIMIT`, `JARVIS_LLM_RATE_LIMIT`, `JARVIS_RATE_WINDOW_SECONDS`, `JARVIS_APPROVAL_TTL_SECONDS`.

### F3. Update `.gitignore`

Add: `output/`, `tmp/`, `:-`, Android build artifacts, `dhruv-ai/` (nested clone).

### F4. Fix Fernet key strategy for ephemeral deploys

**File:** `app/core/provider_secrets.py` lines 18–31

Add `JARVIS_SECRET_KEY` env var support (base64-encoded Fernet key) as primary, file-based as fallback.

### F5. Fix Telegram bot token leaking in error logs

**Files:** `app/channels/telegram.py` lines 380–386, 455–456 and `app/core/redact.py`

1. Strip bot token from httpx error messages before logging
2. Add `/bot[0-9]+:[A-Za-z0-9_-]+/` pattern to `redact.py`

### F6. Clean up stray directories

Document in sprint PR: remove `./dhruv-ai/`, `./:-`, `./output/` (if empty), `./tmp/pdfs/`.

### F7. Tests for Workstream F

- Test `_fernet()` with `JARVIS_SECRET_KEY` env var
- Test bot token doesn't appear in redacted messages
- Verify `.env.example` coverage test passes

---

## Workstream G — Memory cross-mission leakage (priority 1, day 6)

### G1. Fix `candidates()` scope filtering

**File:** `app/memory/store.py` lines 469–489

**Current problem:** `candidates()` with default `scope=""` returns ALL entries including other missions' `mission`-scoped private data (Invariant 5 violation).

**Fix:** When `scope` is empty, exclude `mission`-scoped entries unless `scope_key` matches:
```python
else:
    sql += " AND (scope != 'mission' OR scope_key = ?)"
    params.append(scope_key)
```

### G2. Tests for Workstream G

- Test `candidates(scope="")` does NOT return `mission`-scoped entries with different `scope_key`
- Test `candidates(scope="mission", scope_key="m1")` returns only `m1` entries

---

## Day-by-day plan

| Day | Focus | Deliverable |
|-----|-------|-------------|
| 1 | Map all security paths, confirm findings. Start A1 (shell injection). | Confirmed findings, shell_exec rewrite |
| 2 | Complete A1, A2, A3. Start B1 (SSRF guard). | Shell/dispatch tests passing |
| 3 | Complete B2–B7. All SSRF tests. | SSRF protection complete |
| 4 | C1, C2 (mission recovery). | Boot recovery working |
| 5 | C3–C5 (alerts wiring). D1–D3 (Phase 1 removal). | Alerts live, intent router updated |
| 6 | D4, D5 (greeting, event loop). G1, G2 (memory). | Event loop unblocked, memory isolated |
| 7–8 | E1, E2 (singleton adapters). E3 (main.py split). | Circuit breakers working, main.py decomposed |
| 9–10 | E4, E5 (consolidation, linting). | Code dedup complete |
| 11–12 | F1–F7 (infra hygiene). | All infra items closed |
| 13–14 | Regression, baselines, full `make check`. | Clean PR |
| 15–16 | Buffer / manual acceptance. | Final acceptance |

---

## Acceptance criteria

### Security
- Shell metacharacters cannot execute secondary commands through any node API
- Direct dispatch enforces permission policy for dangerous tools
- `web.fetch`, `http.check`, watchers cannot reach private/loopback/metadata IPs
- Provider endpoint `http://127.0.0.1.attacker.com` is rejected
- OCR tool cannot read files outside allowed directories
- Memory search from mission A cannot see mission B's private entries
- Bot token does not appear in log output

### Functionality
- Trading queries in Telegram route to tools, NOT Phase 1 refusal
- Service restart resumes previously running missions
- Alert rules evaluate on schedule; results appear in `GET /api/v1/alerts`
- `GET /api/v1/adapters/health` returns non-zero adapter count
- Watchers respect configured `interval_seconds`

### Code health
- `app/main.py` under 150 lines; routes in `app/routes/`
- Circuit breaker state persists across calls
- `_now()` / `_parse_ts()` come from one shared module
- `agency/` passes ruff and mypy
- `pytest -q` runs clean (nested clone excluded)
- `.env.example` lists all env vars

### Not part of this sprint
- Login, passcode, auth_store changes (deferred to next week)
- iPhone voice mode, Android phone app, Wear OS changes
- Live order execution or exchange credentials
- PostgreSQL migration or Alembic adoption
- Production deployment, merge, or release

---

## Cursor kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-04-HARDENING-AND-CODE-HEALTH.md`. First inspect the current code and confirm each listed finding against the actual codebase. Work on a dedicated branch and preserve the dirty working tree and untracked files. Priority order: Workstream A (shell/dispatch) → B (SSRF) → G (memory) → C (recovery/alerts) → D (Phase 1 removal) → E (code quality) → F (infrastructure). Do NOT modify login, passcode, or auth_store flows — those are deferred. Add focused tests for every security fix. Run `make check` after each workstream. The Wear OS app is in separate active development — do not modify `android/`. Finish with a diff summary, exact verification commands and results, and known limitations.
