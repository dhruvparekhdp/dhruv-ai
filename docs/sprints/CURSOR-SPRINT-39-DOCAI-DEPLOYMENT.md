# Cursor Sprint 39 — DocAI Deployment and Management from Jarvis

**Status:** Proposed, 1 Dec 2026 · **Track:** Projects (run before Sprint 17)  
**Depends on:** Sprint 23 Part A (Lenovo ready), Sprint 33 (project registry) merged  
**Estimate:** 5–7 engineering days, mostly in `~/personal/ocr`  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Plan:** [`../PROJECTS-INTEGRATION-PLAN.md`](../PROJECTS-INTEGRATION-PLAN.md)  
**Purpose:** DocAI is **not deployed anywhere** (owner, 1 Dec 2026). Run it on the Lenovo (`dhruv-ai`) as a tailnet-only service, managed and monitored from Jarvis, so Sprint 17 (documents to action) has a real backend.

## Why the Lenovo and not EC2

- **EC2** already runs Jarvis, the crypto engine and the NSE engine on a small free-tier instance.
- **DocAI's OCR** (RapidOCR on ONNX, CPU) needs roughly 1–2 GB RAM and about 10 s to start, then runs about 1 s per page.
- **The Lenovo** has 15 GB RAM and 375 GB free disk, and is already on the tailnet; Jarvis on EC2 reaches it privately.
- **Documents are private:** they stay on Dhruv's own machine.

## Starting point (verified 1 Dec 2026)

`~/personal/ocr`:
- FastAPI backend (`backend/`), built with `uv`;
- Alembic migrations;
- SQLite by default (`DATABASE_URL` for Postgres);
- API plus a separate `docai-worker`, or `EMBEDDED_WORKER=true` in a single process;
- `X-API-Key` per tenant;
- `/api/health` unauthenticated;
- 7 test files;
- **no Dockerfile, no deploy workflow**;
- phase P1 done, P2 extraction next.

## Tickets — DocAI repository (branch `sprint/39-deploy`)

### OCR-01 — Container image

A multi-stage `Dockerfile` (Python 3.12, `uv sync --frozen`, non-root user, RapidOCR models baked in at build time, `EMBEDDED_WORKER=true`). It includes:
- a health check on `/api/health`;
- `/version` (Sprint 33 PRJ-05);
- a `docker-compose.yml` with a data volume under `/srv/docai`, bound to `127.0.0.1:8000`.

**Acceptance:** `docker build` passes in CI; the container passes the repository's tests inside the image (`uv run pytest`).

### OCR-02 — CI and deploy workflow

1. **CI** runs on push: lint and tests.
2. **Deploy** on a tag only, to the Lenovo over the tailnet, using the Tailscale GitHub Action with an ephemeral, tagged auth key (`tag:ci`, ACL limited to `dhruv-ai:22`). It builds the image on the Lenovo, runs migrations, swaps the container, checks health, and rolls back to the previous image tag on failure.
3. **Secrets** are kept in GitHub secrets: the Tailscale OAuth client and the SSH key for a `deploy` user restricted to the compose directory.

**Acceptance:** workflow lint (`actionlint`); a dry-run job.

**[OWNER]** Tailscale OAuth client, ACL tag, `deploy` user on the Lenovo.

### OCR-03 — Tenant and keys for Jarvis

Create a `jarvis` tenant with an admin CLI command, documented. The tenant key goes into Jarvis's encrypted provider secrets, never the repository. Add key rotation steps.

**Acceptance:** a CLI test; the runbook section is written.

### OCR-04 — Backups and retention

- **Nightly backup** of the DocAI database and file store on the Lenovo, using the same pattern as the day-1 backup timer.
- **Retention:** uploaded originals deleted after 30 days unless pinned; extracted fields kept until the document is deleted. This matches Jarvis's Sprint 28 inventory.

**Acceptance:** retention job tests.

### OCR-05 — Expose to the tailnet only

`tailscale serve` (or a Caddy sidecar bound to the tailnet IP) publishes `http://dhruv-ai:8000` to the tailnet. ufw denies everything else (day-1 runbook).

**Acceptance:** [OWNER] `curl http://dhruv-ai:8000/api/health` works from `jarvis-ec2` and fails from outside the tailnet.

## Tickets — Jarvis repository

### OCR-06 — DocAI in the project registry and health

Add `docai` to `config/projects.yaml`, with base URL `http://dhruv-ai:8000` (network-guard allowlisted). Its health and version show on the Projects page. Logs come through the Lenovo node (Sprint 23 HS-06) or DocAI's own log endpoint, if added.

**Acceptance:** fixture tests; the Projects card shows DocAI.

### OCR-07 — Smoke test from Jarvis

`scripts/skill_smoke.py --live` uploads a bundled synthetic test PDF (no real personal data), waits for parsing, and checks the text. It runs after each DocAI deploy.

**Acceptance:** the smoke passes on staging [OWNER].

## Out of scope

- DocAI's P2 extraction logic: DocAI's own roadmap; Sprint 17 DOC-03 coordinates.
- A public DocAI product deployment (white-label hosting).

## Done when

DocAI runs on the Lenovo from a tagged release, is reachable only over the tailnet, is backed up, and appears healthy in Jarvis's Projects page, ready for Sprint 17.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-39-DOCAI-DEPLOYMENT.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. DocAI work happens in `~/personal/ocr` with its own tests and PR. The service binds to localhost and is published to the tailnet only. Never commit tenant keys or Tailscale credentials. Use only synthetic documents in tests and smoke checks.
