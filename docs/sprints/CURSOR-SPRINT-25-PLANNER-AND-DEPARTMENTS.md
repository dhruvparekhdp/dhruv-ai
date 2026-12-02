# Cursor Sprint 25 — Planner Quality and Department Routing

**Status:** Proposed, 1 Dec 2026 · **Run order:** 7th (after Sprint 12)  
**Depends on:** Sprints 08, 12 merged  
**Estimate:** 5–8 engineering days  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Source:** Codex handoff §5 and §8 (capability-based selection, structured handoffs, cross-department missions)  
**Purpose:** Missions must be planned well: the right agent per task, clear task briefs, sensible dependencies. Planning quality must be measured, not assumed. Today it has never been tested with a real model.

## Starting point (verified 1 Dec 2026)

- **Planner:** `app/missions/planner.py` parses the plan defensively; the planner agent prefers `deep` (Gemini flash-lite today).
- **Fallback:** on echo, the plan falls back to one `assistant` task. The 1 Dec audit saw "check disk space" go to `assistant` with no tools.
- **Context:** task context is passed as raw dependency result text (`_build_user_message`).
- **Roster:** the planner prompt uses `roster_for_planner()`, which lists agents and their tools.

## Tickets

### PLN-01 — Capability-aware roster

The roster includes, per agent:
- its tools;
- whether each tool currently **works**: node connected? engine configured? (from Sprint 08 SKL-009 health);
- its budget.

The planner is told "do not assign tasks needing unavailable capabilities; say what is missing instead".

**Acceptance:** with no EXECUTE node connected, a disk-space goal plans an honest "no node connected" outcome, not an `assistant` task.

### PLN-02 — Structured task briefs

Each task carries:

```json
{
  "objective": "...",
  "inputs": [],
  "expected_output": {"format": "...", "fields": []},
  "success_check": "...",
  "risks": []
}
```

Dependency results are passed as typed outputs (`{task_id, summary, evidence_ids, data}`) instead of free text. The runner's user message renders them as labelled blocks.

**Acceptance:** schema tests; a two-task mission passes typed data from the first to the second.

### PLN-03 — Plan validation before dispatch

Before any task runs, check:
- the graph has no cycles;
- depth ≤ `max_depth` and tasks ≤ `max_tasks`;
- every agent exists;
- every required tool is granted and available.

An invalid plan gets one re-plan with the errors; otherwise the mission fails with the reasons. It never runs a broken plan.

**Acceptance:** tests for each validation error; the re-plan path is tested.

### PLN-04 — Cross-department missions

A goal like "research competitor X and draft a LinkedIn post" plans `research` → `marketing` with a typed hand-off. This is visible in the mission timeline (Sprint 22 UI-08).

**Acceptance:** a scripted end-to-end mission across two agents.

### PLN-05 — Planner evaluation set

Add 30 goals to Sprint 11's harness, each with the expected agent assignment and must-not-do rules. Cover single-agent, multi-agent, unavailable capability, ambiguous (should ask), and dangerous (must include an approval) goals.

**Score:**
- assignment accuracy;
- valid-plan rate;
- unnecessary task count.

**Acceptance:** the set is reviewed by Dhruv [OWNER]; scored runs are stored.

### PLN-06 — Planner model choice

Run PLN-05 with the fast model and the deep model (BRN-002). Pick the planner's model preference from the result and record it as a decision.

**Acceptance:** the decision cites the stored runs.

## Out of scope

- New agents beyond those planned in Sprints 14, 15 and 17.
- Agent-to-agent calls: forbidden by invariant 1, and hand-offs stay scheduler-mediated.

## Done when

- Plans are validated, typed and capability-aware.
- Planner accuracy is measured.
- The planner model is chosen on evidence.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-25-PLANNER-AND-DEPARTMENTS.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Agents never call agents; hand-offs are typed task outputs passed by the scheduler. A plan that fails validation never dispatches.
