# Cursor Sprint 31 — Fleet Expansion, Desktop Control and Vision

**Status:** Proposed, 1 Dec 2026 · **Run order:** 25th  
**Depends on:** Sprints 08 SKL-001 (safe nodes), 09 (browser on the sandbox node), 23 (Lenovo node), 21 (monitoring) merged  
**Estimate:** 9–13 engineering days plus owner hardware time  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Sources:** `ROADMAP.md` Phases 3 leftovers, 3.5, 5 and 7; `RESTART-PLAN.md` Horizon B; `CLAUDE.md` fleet table  
**Purpose:**
- Bring the full fleet online safely: the i3/12 GB worker and the i5/8 GB sandbox.
- Add fleet-wide safety: a kill switch, wake-on-LAN and central logs.
- Give Jarvis eyes and hands on a desktop through screenshot → act → verify, on the sandbox only, every action approved.

## Starting point (verified 1 Dec 2026)

- **Fleet:** per `CLAUDE.md`, a master plus two workers. Only the PC node protocol exists; no worker is confirmed enrolled.
- **Phase 3 leftovers:** screenshot, AT-SPI and Ansible are not built.
- **Phase 3.5:** segmentation, central logs, kill switch and wake-on-LAN are not built.
- **Phase 5 (vision act → verify):** not started.

## Tickets

### FLT-01 — Enrol the workers [OWNER hardware]

`deploy/nodes/` holds a provisioning script per role:
- **worker:** EXECUTE, STORAGE;
- **sandbox:** EXECUTE, BROWSER, DESKTOP, with `untrusted_ok`.

Each script covers: a dedicated user, roots, the allowlist, Tailscale, the node agent as a systemd service, and automatic updates. Placement stays by capability (D-023): no hostnames in code.

**Acceptance:** scripts pass `shellcheck`; both nodes show in Fleet with the right capabilities [OWNER].

### FLT-02 — Fleet kill switch

`POST /api/v1/fleet/stop`, plus a red button in the Fleet page and a Telegram command `/stopall`. It:
- immediately cancels running node tasks;
- refuses new dispatch;
- drains nodes to `DRAINING`.

It stays stopped until Dhruv resumes.

**Acceptance:** in-flight tasks cancelled, new dispatch refused, resume works (tests).

### FLT-03 — Wake-on-LAN

`fleet.wake(node)` sends a magic packet through a node on the same LAN (the Lenovo), with the MAC addresses recorded at enrolment. A sleeping node is woken before placement when a task needs it, and the wake is logged.

**Acceptance:** packet-construction tests; the end-to-end wake is an [OWNER] check.

### FLT-04 — Central logs

Node agents ship structured logs (no secrets; Sprint 20 redaction) to the master over the existing socket. Logs are searchable per node in the Fleet page and kept 14 days.

**Acceptance:** log redaction tests; retention test.

### FLT-05 — `desktop.screenshot` (sandbox only)

A DESKTOP-capability node tool:
- captures the screen or a window;
- stored as a mission artefact with 7-day retention (Sprint 28 inventory);
- returned as a link plus an optional OCR text layer.

Policy EXTERNAL-equivalent, because the screen may show anything, so it is approval-gated.

**Acceptance:** refused on nodes without DESKTOP; artefact retention test.

### FLT-06 — Act → verify loop

`desktop.act(steps[])` performs a bounded list (at most 10 steps) of click, type, key and wait, using AT-SPI (accessibility tree) first and coordinates only as a fallback. It is DANGEROUS: one approval covers the exact step list. After acting, it takes a screenshot and a vision-capable model checks the expected state. If verification fails, the loop stops; it never retries blindly.

**Acceptance:**
- A fixture app on the sandbox (a simple GTK window) is driven by step lists.
- The verification failure path is tested.
- Every action is behind approval.

### FLT-07 — Reproducible node baseline (JarvisOS seed)

An Ansible playbook (`deploy/ansible/`) for the node baseline: users, Tailscale, the agent, firewall, updates and logging. It is idempotent and checked with `ansible-lint`. This is the seed of ROADMAP Phase 7, not a full OS image.

**Acceptance:** `ansible-lint` clean; a dry run against a container passes in CI.

## Out of scope

- Desktop control on the master or on Dhruv's personal laptop.
- Unapproved actions.
- Android device control (needs the companion app; `CLAUDE.md` platform limits).

## Done when

- All three machines are enrolled and visible.
- One button stops the fleet.
- The sandbox can see and act on a desktop with approval and verification.
- Node setup is reproducible.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-31-FLEET-DESKTOP-AND-VISION.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Desktop tools run only on a node advertising DESKTOP with `untrusted_ok`; every action is approved as an exact step list and verified by screenshot. Placement is by capability, never hostname. The kill switch must work even when the scheduler is busy.
