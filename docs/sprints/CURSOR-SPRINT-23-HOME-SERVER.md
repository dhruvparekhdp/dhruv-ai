# Cursor Sprint 23 — Home Server (Lenovo) as Jarvis's Second Machine

**Status:** Proposed, 1 Dec 2026 · **Run order:** 4th (Part A); Part B is a later decision gate  
**Depends on:** [`LENOVO-DAY1-RUNBOOK.md`](../LENOVO-DAY1-RUNBOOK.md) done by Dhruv; Sprint 08 SKL-001 merged (for HS-06)  
**Estimate:** Part A 5–7 engineering days; Part B 3–5 days plus owner cutover time  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Purpose:** Make the Lenovo a dependable second machine for Jarvis:
- local models;
- keyless search;
- Postgres for tests and, later, production;
- datasets and backups;
- a safe execution node.

Part B plans moving production from EC2 to the Lenovo (master plan decision 1: EC2 until the home server is ready).

## Starting point (verified 1 Dec 2026)

Facts are in [`HOME-SERVER-STATUS.md`](../HOME-SERVER-STATUS.md):
- **Reachability:** reachable from the Mac and from EC2 over the tailnet as `dhruv-ai`.
- **Hardware:** Debian 13, 15 GiB RAM, 375 GB free.
- **Ollama:** running with qwen3 8B/14B, deepseek-r1 8B and llama3.2 3B.
- **Jarvis engine:** `OllamaEngine` exists, but **does not pass tool schemas**, so chat loses its tools on Ollama (Sprint 07 audit).
- **Not running yet:** Docker, SearXNG and Postgres arrive with the day-1 runbook.

## Part A — Second machine

### HS-01 — Infrastructure as files

Add `deploy/home/`:
- `docker-compose.yml`: `pg16` and `searxng`, both bound to `127.0.0.1`, volumes under `/srv`;
- `searxng/settings.yml` with JSON enabled, the engine list, rate limits, and no query logging;
- `ollama.override.conf`;
- the `logind` and battery-threshold systemd units;
- `README.md` mapping each file to the runbook step it replaces.

Secrets come from `/etc/*.env`, never the repository.

**Acceptance:** `docker compose config` validates in CI; files match what the runbook did, and the runbook links to them.

### HS-02 — Host hardening record

Add a script `deploy/home/check.sh` that verifies and prints:
- sleep targets masked;
- lid ignored;
- ufw active with only `tailscale0` allowed;
- unattended-upgrades on;
- containers bound to `127.0.0.1` only (fails if any published port is `0.0.0.0`);
- battery threshold set;
- free disk;
- CPU temperature (`sensors`).

**Acceptance:** runs green on the Lenovo [OWNER: paste output into `HOME-SERVER-STATUS.md`].

### HS-03 — Lenovo endpoints as owner-approved private hosts

- Add `JARVIS_PRIVATE_HOSTS=dhruv-ai:11434,dhruv-ai:8888` to the Sprint 20 network-guard allowlist, so EC2 Jarvis may call the Lenovo over the tailnet and nothing else private.
- Record it as a decision.

**Acceptance:** guard tests: allowlisted tailnet host passes; any other `100.64/10` address is refused.

### HS-04 — Ollama with tools

Make `OllamaEngine.chat()` send the `tools` array and parse `message.tool_calls` (Ollama `/api/chat` format), so the chat ladder works on a local model. Strip Qwen3 `<think>` blocks from replies and keep them out of telemetry text.

**Acceptance:** scripted fixture server tests for a tool call, plain text, and a think block. Live check on the Lenovo with the step 6 tool-call prompt [OWNER].

### HS-05 — Local model as a provider with a role

Register the Lenovo's Ollama through Sprint 08 BRN-008 roles:
- role `fallback`;
- privacy `private-ok`: the data stays on Dhruv's machines and crosses only the encrypted tailnet;
- model chosen from the day-1 benchmark: best tool-calling result at no less than 6 tokens/s;
- a health check (`/api/tags`) feeding `/ready`;
- `kimi-k2.6:cloud` marked `public-only`, because it is not local.

**Acceptance:**
- With Groq and Gemini disabled, a staging chat turn uses tools on the local model and says it answered locally.
- Private turns are allowed on it.

### HS-06 — The Lenovo as an execution node (after SKL-001)

Enrol with `nodes/pc/agent.py` connecting to `wss://jarvis-ec2` over the tailnet. Settings:
- capabilities `EXECUTE, STORAGE, INFERENCE`;
- roots `/srv/jarvis-work`;
- an explicit `--allow` list: `git, ls, cat, df, du, uptime, python3, pytest, docker ps`;
- runs as a dedicated `jarvis-node` user, not `dhruv`.

Not `untrusted_ok`. The i5/8 GB machine is the sandbox (D-023).

**Acceptance:**
- The node end-to-end bypass test from Sprint 08 runs against this node [OWNER].
- `system.stats` and `fs.list` work from a mission.

### HS-07 — Home server health inside Jarvis

Extend `system.stats` with:
- CPU temperature;
- battery level and charging state;
- load;
- Docker container states;
- Ollama reachable.

Add a watcher for SearXNG and Ollama, and an alert for battery under 30% while discharging (power cut).

**Acceptance:** fixture tests; the morning brief's devices section (Sprint 13) shows the Lenovo.

### HS-08 — Backups land on the Lenovo

Put the runbook's nightly Neon `pg_dump` and restore check in `deploy/home/backup/` (units plus script). Add a weekly automatic restore into a scratch database with a row-count comparison; a failure raises an alert through the Jarvis API.

**Acceptance:** script tests with a local Postgres; alert raised on a corrupted dump fixture.

## Part B — Production move plan (decision gate, no cutover in this sprint)

### HS-09 — Migration design

Write `docs/HOME-SERVER-MIGRATION.md`:
- **Target:** Jarvis on the Lenovo, Postgres 16 in Docker (replacing Neon), public access through Tailscale Funnel or the current nginx-on-EC2 proxying over the tailnet.
- **Data move:** Neon `pg_dump` → local restore → row counts compared.
- **Downtime estimate.**
- **Rollback:** EC2 stays warm for 2 weeks.
- **Power and internet outage behaviour.**
- **The CI/CD change:** SSM cannot reach the Lenovo, so use a tailnet SSH deploy job with an ephemeral Tailscale auth key, or a pull-based timer.

**Acceptance:** Dhruv approves or amends the design [OWNER].

### HS-10 — Rehearsal

Run a full staging copy on the Lenovo from the latest backup for one week:
- the scheduler is off;
- Telegram is off;
- the monitoring job is on.

Record uptime, restarts and latency compared with EC2.

**Acceptance:** a one-week report in `HOME-SERVER-STATUS.md`; the go/no-go decision recorded in `docs/DECISIONS.md` and `MASTER-PLAN.md` decision 1.

## Out of scope

- The actual production cutover (a separate owner-led change after HS-10).
- GPU or OpenVINO acceleration experiments (`~/lab-ov` stays untouched; a later idea).
- Fine-tuning.

## Done when

- The Lenovo serves local inference with tools, keyless search, test Postgres and nightly backups, all visible in Jarvis health.
- After SKL-001, it runs node tasks safely.
- The migration design has been reviewed.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-23-HOME-SERVER.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Read `docs/HOME-SERVER-STATUS.md` first and use only recorded facts (benchmarks, versions). Everything runs from files in `deploy/home/`; never put secrets in the repository. Do HS-06 only if Sprint 08 SKL-001 is merged. Part B produces a design and a rehearsal plan; it never cuts production over.
