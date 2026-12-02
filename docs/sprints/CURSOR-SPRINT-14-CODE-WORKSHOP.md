# Cursor Sprint 14 — Code Workshop

**Status:** Proposed, 1 Dec 2026 · **Run order:** 17th · **All-in-one stage:** S11  
**Depends on:** Sprints 08 (SKL-001 node safety), 12 (`python.run`, sources), 10 (code pack) merged; a sandbox node with `untrusted_ok` [OWNER]  
**Estimate:** 8–11 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Earlier design:** [`SPRINT-PROJECT-WORKSHOP.md`](SPRINT-PROJECT-WORKSHOP.md)  
**Purpose:** Jarvis inspects a repository, runs its tests, and proposes a verified patch for a bug or small feature, entirely in a sandbox. **It never pushes, opens PRs, merges or deploys** (scope rule from the handoff).

## Starting point (verified 1 Dec 2026)

- **None of it exists:** no workspace store, no `repo.*` tools, no sandbox runner.
- **Node tools:** `fs.*` and `shell.exec`, unsafe until SKL-001.
- **Sandbox machine:** the i5/8 GB machine is the intended sandbox (D-023), not yet enrolled.

## Tickets

### WKS-01 — Workspaces

**Table** `workspaces`: id, mission_id, repo_url, ref, node_id, path, status, created_at, expires_at.

**Clone:** a shallow clone into `/<root>/workspaces/<id>` on the sandbox node.
- Public repositories by URL.
- Private repositories only with a **read-only** fine-grained token from secrets, scoped per repository [OWNER].

**Cleanup:** removed when the mission ends, unless "keep" is chosen; then expires in 7 days.

**Acceptance:**
- Clone refused outside the root and for non-GitHub hosts unless allowlisted.
- Cleanup test.
- The token never appears in logs or tool output (redaction test).

### WKS-02 — `repo.inspect`

A READ node tool: `tree(path, depth)`, `read(path, lines)`, `grep(pattern, glob)`. Output is capped. It works only inside the workspace.

**Acceptance:** fixture repository tests; path escape refused.

### WKS-03 — `repo.test`

Runs the repository's declared test command:
- detected from `Makefile` (`test`), `pyproject`/`pytest.ini`, or `package.json` scripts;
- confirmed in the mission plan;
- with no network after dependency install (a separate, explicit `repo.setup` step with network, approved);
- capped at 10 minutes and 2 GB.

Returns pass/fail counts and the failing test names.

**Acceptance:** a fixture repository with one failing test reports it precisely.

### WKS-04 — `repo.patch`

The agent provides a unified diff. The tool applies it with `git apply --check`, then for real, re-runs `repo.test`, and returns the diff, the test delta and the files touched. It never commits. Attempts are recorded.

**Acceptance:** applying a bad diff fails cleanly; a good one shows tests going from red to green.

### WKS-05 — `engineer` agent

A YAML agent:
- **tools:** `repo.*`, `knowledge.search` (code pack), `python.run`, `memory.search`;
- **model preference:** deep;
- **budget:** 3 patch attempts, 40 tool calls, 15 minutes.

The prompt requires reading before changing, and the smallest fix. The final report gives the root cause, the diff, the test evidence and the remaining risks.

**Acceptance:**
- A scripted mission fixes a seeded bug in a fixture repository within 3 attempts.
- An unfixable bug ends with an honest failure report.

### WKS-06 — Patch hand-off

The mission result offers the diff as a downloadable `.patch` and a copyable `git apply` command. Dhruv applies it himself. Nothing touches the real repository from Jarvis.

**Acceptance:** UI and API tests.

### WKS-07 — UI

A mission inspector view: file tree, diff viewer and test output (Sprint 22 components).

**Acceptance:** UI test with a fixture workspace.

## Out of scope

- Push, PR creation, merge, release and deploy.
- Multi-repository changes.
- Long-running dev servers.

## Done when

A seeded bug in a real small repository (owner's choice) is fixed with green tests in the sandbox, and the patch is handed to Dhruv.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-14-CODE-WORKSHOP.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Everything runs on the sandbox node; nothing runs in the Jarvis process. No push, PR or merge capability may exist in code. Tokens are read-only and never logged.
