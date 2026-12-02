# Cursor Sprint 18 — Procedures, Independent Verification and Growth

**Status:** Proposed, 1 Dec 2026 · **Run order:** 22nd · **All-in-one stage:** S16  
**Depends on:** Sprints 11 (scorecard), 22 (Agents & Skills Centre UI shell), 23 (local models) merged  
**Estimate:** 7–10 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Source:** Codex handoff §6, §8–9 (backlog IDs SKL-001–007 are renamed PROC-01–07 here, to avoid clashing with Sprint 08)  
**Purpose:** Jarvis gets better with use:
- successful missions become reviewed, versioned **procedures**;
- important outputs are checked by an **independent reviewer**;
- local models are chosen on evidence.

## Starting point (verified 1 Dec 2026)

- **No procedures exist.** `skills.request` logs missing skills (D-041).
- **Agents are YAML;** the planner sees the agent roster only.
- **No independent verification** of mission output; the verify step in Sprint 12 covers chat replies.

## Tickets

### PROC-01 — Procedure schema

Stored in the database with full history, and compatible with agent YAML conventions:

```yaml
id: monthly-salary-summary
version: 3
description: Summarise salary slips and draft a mail
inputs: { documents: list[document_id], recipient: string }
outputs: { draft_id: string }
allowed_agents: [documents]
required_tools: [docai.extract, python.run]
approvals: [review_low_confidence_fields]
verification: [figures_match_python_table, no_values_sent_to_provider]
steps: [extract, review, compute, draft, fill]
provenance: { from_mission: msn_…, reviewed_by: dhruv, reviewed_at: … }
```

**Acceptance:** schema validation tests; invalid procedures cannot be published.

### PROC-02 — Registry and discovery

The planner prompt includes procedures whose inputs match the goal. A procedure **never grants permissions**: each run re-checks agent grants, approvals and budgets (invariant 2).

**Acceptance:** a test where a procedure lists a tool its agent lacks is refused at run time.

### PROC-03 — Run through the scheduler only

`POST /api/v1/procedures/{id}/run` creates a mission with the procedure's steps as the task graph. There is no other execution path.

**Acceptance:** run, park for approval and resume work like any mission.

### PROC-04 — Propose from a successful mission

After a mission completes with `verified` status and no failed tasks, the UI offers "save as procedure". A draft procedure is generated from the mission trace for Dhruv to edit. **It is never auto-published.**

**Acceptance:** a draft is created; publishing requires an explicit owner action (API test).

### PROC-05 — Versioning and rollback

Each edit creates a new version. Runs record the version used. Rollback re-publishes an older version.

**Acceptance:** history and rollback tests.

### PROC-06 — Reliability from real runs

Per procedure: runs, success, verification failures, median time, cost. Shown in the Agents & Skills Centre (Sprint 22 UI-10). **No score without runs.**

**Acceptance:** metric queries tested on fixtures.

### PROC-07 — Independent verification for missions

1. **Reviewer agent.** An optional `reviewer` agent (read-only tools plus the mission's evidence) checks the final output against its evidence before `COMPLETED`. It is on by default for research, documents and engineering missions.
2. **Disagreement.** If the reviewer disagrees, the mission ends `NEEDS_REVIEW` with both views shown.

**Acceptance:** a scripted mission with an unsupported claim ends `NEEDS_REVIEW`.

### PROC-08 — Local model choice on evidence

1. **Re-run the bake-off.** Run Sprint 24's bake-off for the Lenovo's models after Sprint 23 HS-04 (tools on Ollama).
2. **Promote only on evidence.** A local model is promoted to handle a task class (for example, summarising episodes or drafting) only if its scorecard result for that class is within 5 points of the hosted model.
3. **Record it.** Store the decision and its evidence link.

**Acceptance:** the role table is updated only from a stored run.

### PROC-09 — Fine-tune gate review

Run Sprint 11 EVL-005 for each domain. Produce a written recommendation. **No training run.**

## Out of scope

- Auto-publishing procedures.
- Self-modifying prompts.
- Any training run.

## Done when

- A real successful mission becomes a reviewed procedure.
- Procedures run through the scheduler with their reliability shown.
- Missions in risky domains get an independent check.
- Local models are used only where evidence supports them.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-18-PROCEDURES-AND-GROWTH.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Procedures never grant permissions and are never auto-published. Procedure runs go only through `MissionScheduler`. Promote a local model only from a stored evaluation run.
