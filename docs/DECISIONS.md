# Decision log

## Decision id map (1 Dec 2026)

The brain stack and the sprint stack both numbered from D-041. The sprint-stack numbers stay. The brain-stack numbers moved:

| Former id on `cursor/local-first-thinking` | Current id |
|---|---|
| D-041 task workspace | D-052 |
| D-042 project sandbox | D-053 |
| D-043 omitted memory scope | stated in D-043 |
| D-044 brain continuity | D-054 |
| D-045 OCR evidence | D-055 |
| D-046 daily briefing | D-056 |
| D-047 keyless search | D-057 |
| Sprint 45 vault note used D-060 | next free id; D-060 is public web reads |


Why this system is shaped the way it is. Read before changing architecture — several entries exist
because the obvious choice was wrong for a non-obvious reason.

---

## D-001 · Groq model is `openai/gpt-oss-120b`

`llama-3.3-70b-versatile` is retired on **2026-08-16**. `openai/gpt-oss-120b` is Groq's own
recommended replacement. Overridable via `GROQ_MODEL`; do not set it back.

---

## D-002 · Storage is dual-dialect (SQLite + Postgres)

*The dual dialect stands. "Postgres in production" is superseded by D-027.*

Postgres in production, SQLite for local development and tests — so tests need no database server and
run offline. Every query goes through `app/core/db.py`, where `q()` rewrites `?` → `%s` and
`ddl_types()` swaps the divergent type names.

**Cost:** all storage changes must be tested on both. Four dialect differences have already caused
real bugs — placeholders, JSON columns returning `str` vs `dict`, multi-statement DDL (psycopg
rejects it in one `execute`), and timestamp types (D-005).

---

## D-003 · Single-origin PWA served by FastAPI

One service, one certificate, no CORS. The API contract is frozen so the PWA in `app/static/` can be
replaced by a framework later without touching the backend.

**Cost:** no framework ecosystem. Accepted; the constraint keeps the UI simple.

---

## D-004 · Shared passcode now, JWT + passkeys later

A single constant-time-compared `JARVIS_PASSCODE` on every `/api/v1/*` route and the WebSocket
handshake. Small, and enough to keep a publicly reachable URL from being open to anyone who finds it.
The passcode is exchanged for an expiring session token (D-026). The header still works, so the
MCP server and existing curl snippets keep functioning, and it shares the login lockout.

`/health` reports `auth_enabled`, so an unprotected instance is visible rather than silent. An
unset passcode no longer means "open": the process refuses to start (D-026).

---

## D-005 · Timestamps are application-generated with microsecond precision

`CURRENT_TIMESTAMP` has only second granularity. Check-ins made in the same second tied, and
`ORDER BY` fell through to a random UUID — **silently reversing the mood trend chart**.

Two rules follow:

- Write timestamps from Python with `isoformat(timespec="microseconds")` — fixed width, so SQLite's
  lexicographic sort stays chronological.
- **Never compare timestamps as strings across backends.** SQLite returns the ISO string written;
  Postgres returns a `datetime` whose `str()` uses a space instead of `T`. `_parse_ts()` in
  `missions/store.py` normalises both. This one broke only on Postgres — it would have passed every
  local test and failed crash recovery in production.

---

## D-006 · Agents are declarative records, not classes

The roadmap needs ~20 specialists. Twenty classes would each re-implement the same tool-calling loop
slightly differently, and the permission model would drift across them.

An agent is a YAML file — identity, prompt, tools, capabilities, model preference, budget — executed
by one generic `AgentRunner`. Definitions are validated at boot, so a typo fails loudly at startup
rather than mid-mission.

**Adding an agent is adding a file.** If you are writing an agent class, something has gone wrong.

---

## D-007 · Agents cannot call agents · **invariant**

Enforced structurally, not by convention:

- the runner exposes tools, never other agents;
- an agent returns a result or *requests* follow-up work the scheduler may refuse;
- `MissionScheduler` solely owns the task graph, and every dispatch is persisted to `agent_messages`;
- every task carries a `depth`; spawning past `max_depth` is refused, not queued.

Centralising dispatch in one audited place is the whole mechanism. Do not add a shortcut.

---

## D-008 · Permissions live at the tool boundary, not the agent · **invariant**

Danger lives in what gets done, not in who asked. Tools declare a `Capability` and a `Risk`; agents
hold grants. Both gates must pass — the agent's tool allowlist *and* its capability grants — so a
typo in a YAML file cannot hand an agent the ability to spend money.

Agents are never shown a tool they cannot call, which prevents most violations before they happen.
`DANGEROUS` tools always park for approval regardless of grants.

---

## D-009 · Memory is a tool, not shared state · **invariant**

If agents shared a memory object, context would leak between missions by default and the permission
model would be unenforceable. Memory is scoped (`user` / `project` / `mission`) and reached only
through audited, permissioned tool calls.

Context for a task is assembled from its explicit dependency results — never inherited from a growing
global buffer. That is the mechanism behind "no context leak".

---

## D-010 · Leases, not assignments; reconcile at boot

Running 24/7 means surviving crashes and restarts without human intervention.

- A task is **leased** to a runner for N seconds. If the runner dies the lease lapses and boot
  reconciliation returns the task to `READY`. An assignment would hang forever.
- **Boot reconciliation** runs before serving traffic: tasks stuck in `RUNNING` with a lapsed or
  missing lease are requeued; mid-flight missions resume from their task graph.
- **Idempotency keys** stop a retry from re-running work that already succeeded — essential once a
  task has side effects (a message sent, a tap on a real phone).

---

## D-011 · Budgets are checked before every dispatch · **invariant**

Free API quotas are small (Groq: 14,400 requests/day). One planning loop could burn a day's quota in
minutes. Per-mission caps on tasks, depth, tokens, wall-clock and tool calls are checked *before*
dispatch, so exhaustion fails the mission with a stated reason instead of hanging or overspending.

`MAX_ITERATIONS` in the runner is a second, independent ceiling on model round-trips.

---

## D-012 · Honest degradation over simulated success · **invariant**

- No API key → a local `echo` engine that says it is the fallback.
- No search key → `web.search` reports itself unconfigured and suggests `web.fetch`. It does **not**
  invent plausible results.
- Unsupported intent → the agent says the subsystem is not wired up rather than claiming to have run
  something.
- The echo engine emits **no tool calls**, because it cannot reason about when a tool is warranted and
  inventing them would produce confidently wrong actions.

A fabricated answer poisons the reply *and* the training data collected from it.

---

## D-013 · An iPhone can report but never execute · **hard platform limit**

iOS sandboxing forbids inter-app automation. No sideload or entitlement changes this. The owner's
primary phone is a dashboard and approval gate, permanently.

Telemetry still works via an **iOS Shortcuts** automation ("when I connect to <Wi-Fi>" → battery,
device, network → POST to the API) — no jailbreak, no Mac.

The device registry marks this explicitly: `capabilities: [REPORT]` vs `[REPORT, EXECUTE]`, so the
limit reads as a designed boundary rather than a bug.

---

## D-014 · Devices dial out; nothing dials in · **hard constraint**

Phones and laptops sit behind NAT. There is no "Jarvis connects to phone." Every node opens an
outbound WebSocket and holds it; commands travel down the established socket, results back up.

This also makes enrolment clean (token → node session), and makes the host laptop simply the largest
node rather than a required hub.

---

## D-015 · Android control uses the companion app, not ADB

| | AccessibilityService app | ADB over Wi-Fi |
|---|---|---|
| Tap latency | ~2 ms (in-process `dispatchGesture`) | 300–500 ms |
| Android 14+ | works | **port randomised after sleep — breaks automation** |
| Setup | install + one toggle | re-pair after every reboot |

**Cost:** Google Play rejects this class of app. Personal sideload only — acceptable for a
single-user system.

---

## D-016 · The host is the laptop

Jarvis runs on a dedicated machine (i5-1235U, 16 GB, Debian 13) and is reached from anywhere through
a **Tailscale Funnel** URL — a stable public HTTPS hostname with a valid certificate, no domain
purchase required.

16 GB and 10 cores also make a local Ollama fallback engine viable, which no small rented instance
would.

**Cost accepted:** if the laptop is off, Jarvis is down. Reasonable for a single-user assistant.

Cloud *inference* (Groq, Gemini) is unaffected; only hosting is local.

---

## D-017 · Blobs go to object storage, never the database

Vision-agent screenshots run ~300 KB each and would bloat the database within days of device
automation. Screenshots go to S3-compatible object storage with only a URL and hash in Postgres.

**What controls cost is retention, not capacity** — prune screenshots after N days and compact agent
messages once a mission completes.

---

## D-018 · Debian 13 with XFCE, not headless

*Superseded by D-026. The "never the only way in" half of the reasoning still holds.*

Headless would save ~1.5 GB of RAM on a 16 GB machine — the wrong thing to optimise. The owner has
not operated a Linux box without a GUI and would be unable to do basic file management.

XFCE (~600 MB idle) leaves ~15 GB for Jarvis and a local model, and provides a file manager, editor
and terminal. **Cockpit** adds point-and-click admin from another machine's browser.

Jarvis will grow its own Files/System/Terminal panels (Phase 3), but **it can never be the only way
in** — you cannot use Jarvis to fix Jarvis, and a 2 a.m. crash needs a path that does not depend on
the thing that crashed. XFCE + Cockpit is the floor; Jarvis is the ceiling.

---

## D-019 · Telegram is the gateway and the approval channel

Free, works from anywhere, and — the deciding factor — **inline keyboard buttons are the HITL
approval gate**, pushed to any phone with no web-push setup. That solves approvals on the iPhone,
otherwise the weakest surface in the system.

Voice arrives as voice message → Whisper → mission → TTS reply. Not a live call; Discord is the
upgrade path if full-duplex voice is ever wanted.

---

## D-020 · No LangGraph yet

The scheduler is a dependency-driven loop over a persisted task graph; a graph library would wrap
that rather than simplify it, and persistence, leases and budgets are the parts that actually matter.

The nodes are already separated (`router` → `runner` → `scheduler`), so adopting it when the coding
and device subsystems introduce genuine cycles stays a contained change.


---

## D-021 · Memory search is hybrid, local, and brute-force

**Retrieval is hybrid.** Vector search misses exact terms; keyword search misses paraphrase.
Both rankings are fused with Reciprocal Rank Fusion, which combines them without needing their
scores to be on comparable scales -- they are not.

**Embeddings run locally** (FastEmbed, ONNX, no PyTorch). Embedding happens on every write and
every search, which would exhaust a daily API quota quickly, and keeping it local means memory
search still works offline. If the model cannot be fetched, `available()` returns False and search
falls back to keyword-only while *saying so* -- a thin result set must not be mistaken for an
empty memory.

**No vector database, and no pgvector.** 10,000 memories at 384 dimensions is ~15 MB, and scoring
that in Python takes milliseconds. Brute force is fine to roughly 100k entries -- years of personal
use. A Postgres extension would break SQLite parity (D-002) for no measurable gain at this scale.
`store.candidates()` is the seam to change when the numbers eventually demand it.

**Embeddings are stored as base64 float32 in a TEXT column**: ~2 KB per entry (vs ~8 KB as JSON)
and byte-identical on both backends, so no new dialect handling.

**Every entry carries provenance** -- when it was learned and which agent or mission wrote it -- and
the Memory panel makes all of it browsable, editable and deletable. A confidently recalled wrong
fact is worse than no memory, and the only defence is being able to see and correct what the system
believes.

**User deletion needs no approval gate.** That gate exists to hold *agents* accountable to the
human; the human deleting their own memory is the accountability, not a thing to be checked.


---

## D-022 · Dependency policy: no third-party *services*, libraries are fine

The requirement was "99% from scratch, avoid third-party library". Taken literally that means
hand-writing an HTTP server, WebSocket framing, TLS and the Postgres wire protocol — months of work
for a less secure result, and Jarvis would never ship.

The line that actually serves the goal is **logic vs plumbing**:

- **Write the logic.** Orchestration, scheduling, permissions, retrieval, risk gates. Already true:
  the BM25 ranking, rank fusion, cosine similarity, mission scheduler, lease/reconciliation and
  permission model are all hand-written, not imported.
- **Import the plumbing.** FastAPI, uvicorn, psycopg. Boring, replaceable, and not where the value is.
- **No third-party services.** No SaaS, no hosted memory, no vendor lock-in, nothing phoning home.
  This is the part that matters for sovereignty, and it is absolute.

Rule of thumb: no new library for anything writable in ~200 lines. New dependencies get a line here
explaining why.

Worth noting the source plan's own "from scratch" KVM imports `pynput`, `pyperclip` and `pyautogui` —
three third-party libraries in the snippet meant to demonstrate avoiding them.

---

## D-023 · Nodes advertise capabilities; roles are not hardcoded

The source plan assigns fixed roles to fixed IPs — *Node 3 = sandbox at 192.168.1.103*. That breaks
the moment a laptop is added, removed, repurposed or simply off.

Instead a node registers what it **can do**, and the scheduler places work against those
capabilities:

```yaml
node_id: bench-01
ram_mb: 16384
cores: 10
capabilities: [EXECUTE, INFERENCE, STORAGE]
untrusted_ok: false
```

Consequences:

- the fleet works with one node or five, with no config change anywhere;
- a node going offline reschedules its work automatically (the lease machinery in D-010 already
  does this);
- hardware can be repurposed by editing one line on that node;
- the count genuinely stops mattering, which is what "make it dynamic" requires.

Current hardware settles naturally into: i5/16 GB → master (orchestrator, Postgres, memory);
i3/12 GB → inference (a 7B model fits in 12 GB); i5/8 GB → sandbox (isolation matters more than
speed). None of that is written into code.

---

## D-024 · Worker nodes are headless; the KVM is deferred

The main node keeps XFCE (D-018 — the owner has to be able to operate it). Spare laptops run
**headless**, lid closed, reached over SSH and Cockpit.

That decision removes the KVM requirement rather than solving it: a shared keyboard/mouse exists to
drive several *monitors*, and headless nodes have none. The source plan asks for both headless
workers and a KVM across them, which is self-contradictory.

Two further reasons the scratch-built KVM was declined:

- the supplied code uses `pynput`/`pyautogui`, which are **X11-only**. Debian 13 defaults to
  **Wayland**, where global input capture is blocked by design — so it would not run on the very OS
  the same document recommends;
- the source plan rates it ~40% rework, mostly clipboard feedback loops and display-server quirks.

Revisit only if monitors are attached to the spare machines. Deskflow solves it for free in the
meantime.

---

## D-025 · Clocks must be synchronised across nodes

Ordering in this system depends on microsecond timestamps (D-005), and a mood chart has already
rendered backwards once from a timing bug. Across several machines with drifting clocks, task
ordering and lease expiry break in ways that are extremely hard to debug — a node could expire a
lease that has not actually lapsed, and duplicate work.

`chrony` on every node, installed by the provisioning playbook. Cheap insurance against a whole
class of distributed-systems bug.

---

## D-026 · The host is headless; Cockpit is the way in

Supersedes D-018. The host was installed with no desktop environment: the owner is comfortable over
SSH, and a server's desktop is RAM and attack surface that nobody looks at.

D-018 had two arguments, and only one was about GUI comfort. The other survives: you cannot use
Jarvis to fix Jarvis, so a 2 a.m. crash needs a way in that does not depend on the thing that
crashed. **Cockpit** (web admin on port 9090: files, terminal, logs, services) is that way in, at
about 50 MB instead of a desktop's 1.5 GB. It is installed in host setup step one, before Jarvis.

---

## D-027 · SQLite on the host; Postgres stays supported, not default

Supersedes "Postgres in production" in D-002. The Postgres default existed because Render's
filesystem was ephemeral — a SQLite file would vanish on every deploy. The host is a laptop with a
persistent disk and Jarvis has a single writer, which is SQLite's best case.

The dual-dialect code and the Postgres test run stay. They cost little, they have caught four real
bugs, and they keep the option open if a second writer ever appears.

---

## D-028 · Jarvis's job is control plane, not product host

Jarvis watches and steers the owner's other systems; it does not run them. The crypto engine keeps
its own risk machinery and host; the shop stays on Netlify and Supabase. Jarvis checks their health
over HTTP, alerts on change, and can do bounded chores under approval.

Why: a trading engine or a shop that depends on a laptop at home inherits that laptop's power cuts.
The arrow points one way — Jarvis depends on them being observable, never the reverse. Shared ideas
(the crypto engine's per-model LLM budgets) are ported as code, not called at runtime.

---

## D-029 · Jarvis gets its own Telegram bot, long-polled

Telegram allows one `getUpdates` consumer per bot token; two programs polling the same token take
each other's messages at random. The crypto engine's bot is outbound-only today, but sharing it
would make "Jarvis didn't answer" a race. A second bot costs nothing.

Long-polling dials out, so it keeps D-014 (nothing dials in) and works with or without Funnel. Only
the owner's chat ID is answered — on Telegram there is no passcode header, so that check *is* the
gate, and it lives in the channel, not in each command.

---

## D-030 · A native iOS app, as a client and a reporting device

Revises the earlier "todos UI in the PWA only, native iOS parked" call. The PWA can't be reached by
Siri, can't run from a Shortcuts automation, can't use Face ID, and can't read the phone's own
state. Those are exactly the parts of *Reach* and *Attunement* (VISION.md) a phone is for.

What it is, and what it isn't:

- **A thin client.** Every rule — two active tracks, one next item, the approval gate, memory —
  stays server-side, tested once. The app never re-implements one.
- **A reporting device, not a node** (D-013). It can't hold a socket or execute; it reports in short
  bursts to `/api/v1/devices/checkin`, a separate module from `app/nodes/`.
- **Free Personal Team, no extensions.** Three free-signed apps fit on the phone and extensions
  count, so Siri and Shortcuts go through App Intents in the app target.
- **Shortcuts automations are the background mechanism.** A free-team app can't schedule itself;
  automations trigger on arriving, leaving, charging, Focus — events the app could never observe —
  and give location context without the app holding a location permission.
- **Approve always asks for Face ID; deny never does.** Saying no must never be harder than yes.
- **Telegram stays the push channel.** Remote push needs the paid program.

New data sources arrive one permission at a time (the access ladder in `ios/README.md`), each with
a stated reason, never as a bundle.
## D-031 · External feeds share one adapter client

Market data and any later HTTP integration go through `app/adapters/`, not a
private `httpx` call inside a tool.

The client is the boundary agents see. A timeout, a 5xx, or an open circuit
comes back as `unavailable`. Raising would either crash the task or invite the
model to invent the payload the feed did not return.

Retries are GET-only and jittered. A retried POST can apply twice, and identical
backoff makes every replica retry together. Each adapter has its own circuit so
one dead feed does not block the others. `data_as_of` older than that adapter's
threshold is stale even when the payload says it is fresh — feeds cache the flag.

Credentials are an env-var name (or an injected secret source) read at call time.
The value is placed on the request header and nowhere in the log line. httpx
exception strings are not logged, because they can echo request headers.
## D-032 · The process refuses to run open

D-004 left an unset `JARVIS_PASSCODE` as "auth off", and the host unit bound `0.0.0.0`. Both are
how a personal assistant ends up reachable with no gate: a missed env var, or a copied unit file.

- **No passcode, no process.** Startup raises before the database is opened and before a socket
  accepts `/health`. The only exception is `JARVIS_DEV_INSECURE=1` **and** a loopback bind, which
  logs a banner that authentication is disabled.
- **Loopback is the default.** `JARVIS_HOST` defaults to `127.0.0.1`, and `python -m app` binds
  that. `uvicorn --host 0.0.0.0` is the address that is actually checked, and it is refused unless
  `JARVIS_ALLOW_PUBLIC_BIND=1`. Tailscale Funnel proxies to localhost, so the host does not need
  to listen on every interface.
- **The passcode is hashed, then compared** with `hmac.compare_digest`, so a short guess cannot
  return early on length. Failed attempts — login body or `X-Jarvis-Passcode` header — share one
  counter. This is a single-user system; a per-IP bucket would let an attacker rotate around it.
  After N failures (default 5) the door locks, backing off from 30 seconds up to 15 minutes. A
  correct passcode does not skip the window. A session that was already issued keeps working.
- **Sessions expire.** `POST /api/v1/auth/login` returns a bearer token (default 12 hours,
  `JARVIS_SESSION_TTL_SECONDS`). `POST /api/v1/auth/logout` revokes it. The PWA stores the token,
  not the passcode. The passcode header remains valid so existing clients do not break, and it is
  the credential logout does not erase.

Sessions and the lockout are in memory. A crash drops both. Sessions fail closed (log in again).
Resetting the lockout requires restarting the process, which a remote attacker cannot do.

The static shell (`/`, `/static/*`, the manifest, the service worker) stays unauthenticated so the
lock screen can load. `/health` stays unauthenticated for uptime probes.
## D-033 · The HTTP surface is an allowlist

The PWA is same-origin (D-003), so the default deploy grants no cross-origin access. A second
origin (the Ionic dev server, for example) is named in `JARVIS_CORS_ORIGINS`. `*` is parsed out
and ignored: Starlette's CORS middleware, given a star plus credentials, reflects whatever
`Origin` the browser sent and attaches `Access-Control-Allow-Credentials`, which is any website
calling the API as the operator.

The shell ships one script and one stylesheet. The content security policy is `default-src
'self'` with `frame-ancestors 'none'`, and it does not allow `unsafe-inline` or `unsafe-eval`.
The mission progress width is set through the CSSOM so the policy does not need an inline-style
exception. `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and
`X-Frame-Options: DENY` go out on every response, including the 500 the server-error middleware
builds outside the header middleware.

There is no upload route. Bodies that claim to be a file (`multipart/*`, images, audio, video,
pdf, zip) are refused, and every body is capped (default 1 MiB) before it is read.

Mission starts and model calls (`POST /command`, `POST /mood`) share one process-local window
each. A per-address bucket would let one client rotate addresses around the limit, and this is a
single-user system. The windows live in memory; a restart clears them, which only helps someone
who can already restart the process. A rejected mission start is refused before a row is written.

Outside `JARVIS_DEBUG`, a failed turn says "Engine failure." and an unhandled exception says
"Internal server error." The exception text, traceback, and any connection string stay in the
log. Debug mode includes them, because that is how a local failure gets diagnosed. A telemetry
failure on `/health` reports `unavailable` rather than the exception string.
## D-034 · Approvals bind to one exact action

`DANGEROUS` still always parks (D-008). Calls that leave the machine (`external`:
`web.fetch`, `web.search`) park as well, even though their older risk label is `SAFE`,
because that label only meant "no local mutation".

The gate is `execute_tool`, not the prompt. An approval stores who decided, when, the
decision, the mission id, and a SHA-256 of the tool name plus canonical params. Execution
recomputes the hash. A different argument, a second use, or an age past 15 minutes
(`JARVIS_APPROVAL_TTL_SECONDS`) is a denial, and the handler does not run. The row is in
the mission database, so a restart still has it.

The full table is `docs/architecture/permission-matrix.md`. Unregistered names are denied.
There is no default allow.
## D-035 · Personal tasks are not mission steps, and agents only suggest

`work_tasks` is a third list. Mission `tasks` are steps the scheduler runs.
Todos are the two-track focus tool. Personal tasks are the user's own items:
a title, notes, an IST due time, a priority, tags, and an optional link to a
mission, a brand, or a content item.

A due value with no timezone is Asia/Kolkata. The machine clock is not
consulted, because the host runs in UTC and an evening reminder would land
on the wrong evening.

Recurrence is daily, weekly, or monthly. Completing an occurrence files the
next one in the same series. Monthly recurrence clamps the day, so 31 January
is followed by 28 February, and that occurrence is followed by 28 March.

An agent tool can only insert `suggested`. The store refuses any other status
from an agent. The user accepts a suggestion before it is open, and only an
open task can be completed. The table is not named `tasks` because that name
is the mission graph.

---

## D-036 · trading-v1 is a read-only contract, not an order API

`crypto-signal-engine` and `nse-trade` are other systems. This repo holds the
shared envelope (`app/contracts/trading_v1/`) and two GET clients
(`app/adapters/trading/`). Jarvis does not mount `/integration/v1`.

`mode` is `paper`, `shadow`, or `research`. There is no live value, so a feed
that claims live fails validation instead of being treated as a quieter paper
read. Prices and quantities are decimal strings so a JSON number cannot round
a fill. Money carries an explicit currency.

`is_stale: true` and an old `data_as_of` both force a stale read. The JAR-011
client looks at a field named `stale`; the trading client keeps that age check
and also honors `is_stale`, and it returns the full envelope so `mode`,
`errors`, and `source_engine` stay visible.

The engine compares `Authorization: Bearer` with `INTEGRATION_API_TOKEN` using
`hmac.compare_digest`, and an empty expected token fails closed. The clients
read `CRYPTO_INTEGRATION_API_TOKEN` and `NSE_INTEGRATION_API_TOKEN` so the two
feeds do not share one secret by accident.

---

## D-037 · Analysts read the trading adapters and cannot order

`crypto_analyst`, `nse_analyst`, `portfolio_analyst`, `risk_analyst`, and
`trading_research` are YAML definitions on the same runner as every other
agent. Their only tools are `trading.crypto.read` and `trading.nse.read`.
Capability is READ and risk is SAFE, so a read is not parked as if it were a
write.

Order-like tool names are denied in `check_permission` before the allowlist is
consulted. An approval prompt is the wrong control for a place, cancel, or
transfer: the call should be impossible.

The runner checks the summary against the tool headers. The source engine and
`data_as_of` have to match the read. Stale or unavailable input has to be the
first line. A symbol that was not in a positions read fails the check, the
draft is sent back, and after the retries the task fails with the draft
discarded. A signal is not a holding.

---

## D-038 · Outcome stats are computed in Python

Win rate, expectancy, drawdown, and streaks are arithmetic on closed paper and
shadow trades. A model that is handed the raw fills will round them and then
sound sure. `app/analytics/outcomes.py` does the arithmetic with `Decimal`.
The outcomes tools return that sheet, and the runner rejects a narration that
omits the sample size, the period, or the under-30 warning, or that cites a
figure the sheet does not contain.

Books are split by mode and currency. Research trades are not outcomes. An
open trade is not a result. Profit factor is undefined when nothing was lost,
rather than a made-up infinity. Max drawdown is the peak-to-trough drop of
cumulative pnl from a zero start, in pnl currency. The percent of that peak
is a separate field used by the drawdown alert (D-039).

---

## D-039 · Trading alerts stay in the app, on IST

Signal strength, engine age, drawdown, and a risk-limit breach are evaluated
in Python and written to an inbox table. There is no mail, webhook, or push
path. A condition at the threshold does not fire: strength and drawdown use
strictly greater-than, and a feed is stale only when `data_as_of` is older
than N minutes. A missing timestamp is not treated as stale.

Quiet hours are the Asia/Kolkata wall clock, `[start, end)`, wrapping
midnight. A row suppressed for quiet hours is not a delivery, so it does not
start the dedupe window. The inbox lists delivered rows only.

Drawdown percent is `(peak - equity) / peak` on the same walk as the currency
drawdown. When the book never trades above zero the percent is absent and the
rule does not fire.

The daily briefing is a mission whose five sections (market, signals,
positions, performance, alerts) are filled before the mission is stored, each
with its own as-of. The tasks are already SUCCESS. Leaving them READY would
hand the text to the planner, which can drop an as-of or name a symbol the
positions read did not return. Performance figures come from the outcome
arithmetic, not from the engine's performance object.

---

## D-040 · OCR is a read, and a missing service is not a document

`extract_document` posts one local file to `POST /v1/extract` through the
shared adapter client. The service returns an envelope whose `data.fields`
each carry a name, a string value, a confidence from 0 to 1, a page, and a
four-number bbox. The tool text gives the agent the value and the confidence.
A field whose confidence is strictly below `OCR_REVIEW_CONFIDENCE` (default
0.8) is marked for review. 0.8 itself is not.

The call is not retried. Uploading the file twice would be a second
extraction, and the client already refuses to retry anything except GET.
With `OCR_BASE_URL` unset the adapter is a stub: no socket, no fields. A
timeout, a 5xx, an open circuit, or a body that is not the envelope is
reported as unavailable or invalid, and the field list stays empty.

The token is `OCR_API_TOKEN`, read at call time. The local path is not sent;
only the file's base name is. The tool is capability READ and risk SAFE.

## D-041 · Chat answers through the assistant's tools and climbs a ladder

Chat used a single completion with no tools, so "what is my iPhone's battery"
was answered from general knowledge while the check-in sat in the database.
Chat now runs the assistant definition through `AgentRunner`, renamed `chat`
for budgeting, with no approval hook: external and dangerous tools are refused
in chat and stay mission-only. Mood replies keep the plain completion.

When a turn cannot finish with its own tools and knowledge, the model climbs:
`brain.escalate` (one re-run on the deep chain, which cannot escalate again),
`missions.propose` (the orchestrator, not the model, dispatches it through
`MissionScheduler` under the missions rate limit), then `skills.request`
(filed in `skill_requests`, one row per skill, ranked by `times_hit`, read at
`GET /api/v1/skill-requests` for sprint planning). The first two are requests
read from the run's tool log after the turn; their handlers act on nothing.
These three tools are added to chat at runtime and are never in an agent YAML,
because inside a mission there is nobody downstream to act on them.

## D-042 · Wikipedia and Wikidata are read without an approval

Owner decision, 1 Dec 2026. "Who is Narendra Modi" should not wait on an
approval card. `knowledge.lookup` is policy READ, not EXTERNAL, and runs in
chat. That is safe only because of how narrow it is: the three endpoints are
constants in `app/tools/cloud/knowledge.py`, redirects are not followed, the
model supplies nothing but the topic text, and the response is read-only
encyclopedic content. Any tool where the model chooses the URL (`web.fetch`,
`web.search`, a browser) stays EXTERNAL and parks for approval.

Two honesty rules come with it. Search ranking is not trusted for names (the
top hit for "Narendra Modi India" is his wife's article), so a title must
match the words asked; otherwise the extract is withheld and the user is told
there is no article. For a person, current roles come from Wikidata and the
ones Wikipedia's own description mentions are explained first, so a Prime
Minister is not introduced by a parliament seat. A Wikidata outage drops the
roles, not the answer.

## D-043 · Outbound HTTP is public, pinned, and explicit

Every outbound call except the adapter's own retry loop goes through
`app/core/netguard.py`. The adapter pins its base URL with the same rules
before it connects. A name is resolved once per hop and the connection uses
that address. Private, loopback, link-local, CGNAT, metadata, and IPv6
unique-local addresses are refused, including on redirects. An owner allowlist
(`JARVIS_NET_ALLOW`, `host:port`) is the only exception, so a tailnet Ollama
can be named without opening the rest of the private network.

The first-passcode page also refuses `X-Real-IP`. Memory search with no scope
is user and project only; a mission sees only the scopes in its agent file,
and chat never sees mission scratch. `extract_document` reads only
`JARVIS_UPLOAD_DIR`. A missing provider-key file is not replaced when rows
already exist. Follow-up tasks stop at `Budget.max_depth`. Watchers wait for
their own interval. Logs redact bot tokens, bearer values, database URLs, and
configured provider keys. There is no JWT signing secret in this build.

## D-051 · The next sprints start as local contracts, not as finished products

D-044 through D-050 stay reserved for the projects track (trading reads, control-v1,
and the permission center). This decision does not take those numbers.

Owner request, 1 Dec 2026: start every remaining sprint. The ones that need a
machine, an engine repository, AWS, or a model download are recorded as
blocked. The local contracts that can be tested here are:

- The persona is `config/persona.yaml`, loaded at startup and appended to the
  chat and mood prompts. A bad file refuses to load.
- Session context is assembled per source, capped, and wrapped so source text
  cannot grant a tool. Private sources are dropped for a public-only provider.
- Times shown to the owner use Asia/Kolkata.
- `validate_plan` rejects a cycle, an unknown agent, a dangling dependency,
  and a plan over the budget. A cyclic or dangling graph is sent back to the
  planner once. A second invalid graph is rejected and is not run.
- `permission_policy` is seeded from the current tool levels and never
  overwrites a row. `check_permission` is unchanged.
- A trade proposal is stored only for a paper book. Live is refused. Risk
  checks are pure functions and hash the same verdict for the same inputs.
- The privacy inventory counts tables that exist and says "not created" for
  the rest. Health signals stay off. A dataset id must be on the allowlist.
  An import zip cannot contain `..`. A procedure record is not executable.
  The fleet kill switch refuses new dispatch. Other projects report
  unconfigured until they are connected.

---

## D-052 · A task workspace is read before it is run

`POST /api/v1/project-workspaces` reserves one empty directory under
`JARVIS_WORKSPACE_ROOT` and records it for a mission and task. The directory
starts durable as `PREPARING` and becomes `READY` once that row is stored.
Ready means the directory can be inspected. It does not mean a repository was
cloned or a command was run.

`repo.inspect`, `repo.read`, and `repo.search` are capability READ and risk
SAFE. They accept a workspace id from the same mission, resolve the path, and
refuse `..`, a symlink, or a path that leaves that directory. Secret-shaped
paths (`.env`, keys, `.git`) are skipped. README text, manifests, and search
lines are returned as untrusted data and are redacted. Nothing in those tools
starts a process.

---

## D-053 · Project checks run in a sandbox or not at all

Repository intake copies a public HTTPS repository, or a directory under
`JARVIS_LOCAL_REPOS`, into the task workspace. The copy is shallow for a
remote: no submodules, no Git LFS, no hooks, and no credentials in the URL. A
read-only GitHub token, when set, is given to that clone through an askpass
helper's environment. It is not placed on the git command line, written to the
workspace, or passed into a sandbox. Only `github.com` on port 443 is accepted,
and that name must resolve entirely to public addresses. Redirects are
disabled. The original directory is not modified.

`repo.diff` and `workspace.write_patch` stay inside the task directory.
`workspace.run_check` accepts a profile name. The server builds the container
command: no privileged mode, no host network, no Docker socket, and no host
home mount. Network and a localhost preview port require their own grants.
If Podman or rootless Docker is not configured, the check is refused and the
README is not executed. A repeated failing check stops the repair loop. The
loop does not invent a passing result. Push, pull request, merge, and release
are not grant categories.

---

## D-054 · Brain continuity stays reviewable and bounded

Session history is read from telemetry for that session. It is not a second
conversation log, and the client does not submit it. The character contract
is a versioned file, snapshotted onto the trajectory.

"Remember that ..." creates a memory candidate. Accepting it writes a fact
through the existing memory store. Consolidation may propose preferences. It
does not write facts, and the same trajectory set returns the same episode.

A reviewed procedure can answer with a fixed reply. It cannot run a tool or
skip a dangerous-tool approval. Research mode may make one external call
after the local model, plus one failover if that call fails. Fast chat keeps
the existing provider chain. Local mode does not leave the machine.

---

## D-055 · OCR evidence stays in the OCR service

Jarvis does not parse documents itself. It uploads one file to the OCR
service's `/v1/documents` API, polls that document, and reads evidence.
The API key stays in `OCR_API_TOKEN` and is sent as `X-API-Key`. The upload
is not retried. A duplicate hash returns the existing document.

Extracted text is untrusted evidence for the current call. A low-confidence
or missing field is not a fact. The tool may suggest a memory and does not
write one. Customer files stay in the OCR tenant store.

---

## D-056 · The daily briefing is opt-in and at most once

The briefing job wakes hourly and then applies the IST clock, quiet hours,
and a delivery row keyed by the local date. Quiet hours do not write that
row, so the same day can still send once quiet hours end. A claimed day is
not sent again after a retry or a restart.

`JARVIS_BRIEFING` must be set to 1. The message lists due todo titles and
watcher names with their last state. It does not include todo notes or
watcher URLs. Market and portfolio sections stay unavailable until a verified
read-only feed exists. A missing read is unavailable, not a zero balance.
Delivery status is `GET /api/v1/briefing`. The text itself stays on the mission.

---

## D-057 · Search does not require a paid key

`web.search` uses `SEARXNG_URL` when it is set. That URL is the operator's
choice, so a loopback SearXNG is allowed. If it is unset and `SEARCH_API_KEY`
is set, the call uses Tavily. If both are unset, the query is not sent and
the result says unavailable. Page scraping is not the basic path. A failed
response is reported. Results are not invented.

Snippets are not page reads. `web.fetch` follows redirects one hop at a time
and refuses private, loopback, and metadata addresses. Page text and search
text are untrusted evidence.

A query that looks like a secret or a private identifier is not transmitted.
Public `web.fetch` and `web.search` no longer wait for an approval card (D-060).

Arithmetic and one exact stored user fact are answered in Python. Those turns
do not call Groq or Gemini. Research mode is still one deliberate external
model call, plus one failover.

A Claude export is quarantined and previewed. Only an accepted user proposal
becomes memory. Assistant text does not. Deleting the import deletes the
derived fact, and the memory audit keeps the deletion.

## D-058 · Memory stays in-process; Hindsight waits

Vectorize's Hindsight needs Docker, Postgres `pgvector`, and a second service.
That breaks the SQLite test run (D-002) and makes memory shared state (D-009).
Typed categories, a disputed flag, and relational links live in `app/memory/`
and `app/vault/` instead. Revisit Hindsight only if that store passes about
50,000 entries.

## D-059 · Episodes and memory candidates have one schema each

The brain stack and the continuity stack both created `episodes` and
`memory_candidates`. `CREATE TABLE IF NOT EXISTS` does not widen a table, so
the package that ran second queried columns that were not there.

`app/brain/` owns the canonical columns. A session episode keeps
`source_kind`, a numeric `confidence`, and `status = 'active'`. A day or week
roll-up keeps `period_key` and stores its word confidence in
`confidence_label` with `status = 'period'`, so it does not collide with the
active-session unique index. A chat proposal keeps the brain columns; a
continuity "I moved to" fact uses `body`, `source_turn_id`, and
`status = 'pending'` on the same table.

An existing database is copied once into that shape. The copy runs before
either package writes, in whichever order `init_db()` is called.

---

## D-060 · Public web reads do not wait for an approval card

`web.fetch` and `web.search` stay on the network guard: private, loopback,
link-local, and metadata addresses are refused, and a secret-shaped query is
not sent. That is the boundary that used to be an approval card. Both tools
are policy READ, and chat is given them directly, so a page summary does not
open a mission just to park the same read.

`http.check`, trading reads, and OCR stay EXTERNAL. A mission that was offered
tools and only reached the echo engine is a failed task, not a completed one.
A Groq or Gemini key saved in the UI is the key the next mission uses.

---

## D-098 · Dhruv-AI is the only assistant surface · **product**

No third-party AI chat box, iframe, or white-label assistant UI (ChatGPT, Claude,
Gemini web widgets, Intercom AI, etc.) is embedded in the PWA or clients.

Humans talk only to **Dhruv-AI** (web, Telegram, iOS, later watch/Android). External
**inference APIs** (Groq, Gemini, Ollama) remain allowed as swappable engines behind
`app/agent/engines.py` — they are electricity, not the product.

Owner guide: `docs/OWN-AI-OWNER-GUIDE.md`. Chat plan: `docs/brain/ASSISTANT-CHAT-PLAN.md`.

---

## D-061 · One context assembler for chat · **brain**

`app/brain/context.assemble` is the only builder of a chat turn's system prompt and
message list. Orchestrator helpers that separately injected conversation and memory
into `effective_prompt` are removed. Reference fencing is done inside the assembler
(via `app/agent/context` fences), not as a second post-pass that duplicates content.

## D-062 · Deterministic maths locally, sandbox later · **brain**

Until the sandbox node runs `python.run`, arithmetic uses a local `math.run` tool
(no network, CPU/RSS/temp caps). Same tool moves to the sandbox unchanged in Sprint 23.

## D-063 · Deep escalation is a configured model · **brain**

`JARVIS_DEEP_MODEL` (provider:model) and `JARVIS_DEEP_DAILY_CALLS` (default 20) gate
`brain.escalate`. Unconfigured or exhausted → honest refuse, never a silent re-run on
the fast model.
