# Cursor Sprint 49 — Fleet Desktop, Vision Act-Verify Loop & JarvisOS Packaging

**Status:** Proposed, 2 Dec 2026  
**Depends on:** `dev/marathon` (Sprint 31 `FLT-*`, Sprint 23 `HS-*`)  
**Estimate:** 7–9 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md)  
**Source specs:** `docs/ROADMAP.md` (Phase 3 open items, Phase 5 Vision-verified automation, Phase 7 JarvisOS)  
**Purpose:** Close the remaining Phase 3/5/7 roadmap items: `fs.move` first-class node tool, `screenshot` + act->verify desktop automation loop with object-store retention, and JarvisOS Debian `live-build` + `systemd` packaging templates.

---

## Tickets

### OS-01 — `fs.move` First-Class Node Tool
1. Implement `fs_move(src, dst, overwrite=False)` in `nodes/pc/agent.py` with full path-jail validation on **both** `src` and `dst`, symlink escape prevention, and overwrite-approval enforcement (`PolicyLevel.DANGEROUS` when `overwrite=True` or moving across directories).
2. Register `fs.move` in `app/tools/node/` and `app/permissions/policy.py`.

**Acceptance:** Path-traversal, symlink-escape, and overwrite-refusal tests pass.

### OS-02 — Screenshot Capture & Vision Act->Verify Loop
1. Add `desktop.screenshot` and `desktop.act` (`tap`, `type`, `hotkey`) interfaces in `nodes/pc/agent.py` behind `PolicyLevel.DANGEROUS` (using fixture/mock backend in tests; `ydotool` / AT-SPI / `grim` on Linux).
2. Store screenshots in local/S3-compatible object storage (never the SQLite/Postgres DB, per `D-017`), with a scheduled retention pruner (`JARVIS_SCREENSHOT_RETENTION_DAYS`, default 7).
3. Implement `app/agents/vision_loop.py`: bounded `act -> screenshot -> verify` loop (max 5 steps) that stops immediately if verification fails.

**Acceptance:** Vision loop tests with scripted screenshot fixtures verify bounded retries, object-store-only storage, and retention pruning.

### OS-03 — JarvisOS Packaging Templates (`deploy/jarvisos/`)
1. Create `deploy/jarvisos/` containing:
   - `systemd/jarvis-server.service` and `systemd/jarvis-node.service` (using `LoadCredential` / `DynamicUser` hardening).
   - `live-build/config` skeleton + `first-boot-enroll.sh` wizard script.
   - Validation test (`tests/test_jarvisos_packaging.py`) checking shell syntax (`bash -n`), systemd unit keys, and no hardcoded secrets.

**Acceptance:** Packaging lint/syntax tests pass in CI.

---

## Done when

- `make check` passes.
- `docs/sprints/reports/SPRINT-49-REPORT.md` written.

## Kickoff prompt

```
Read CLAUDE.md, docs/ROADMAP.md, docs/sprints/CURSOR-SPRINT-RULES.md, and docs/sprints/CURSOR-SPRINT-49-DESKTOP-VISION-AND-JARVISOS.md in full.
Implement OS-01 through OS-03 with failing tests first, one commit per ticket. Run make check and write docs/sprints/reports/SPRINT-49-REPORT.md.
```
