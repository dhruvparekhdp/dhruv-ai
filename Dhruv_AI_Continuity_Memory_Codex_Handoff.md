# Dhruv AI / Jarvis — Continuity Memory & Codex Handoff

**Prepared:** 28 November 2026  
**Purpose:** Transfer the current product, architecture, agent/skills planning, and repository context into a Codex chat so work can continue without repeating decisions.

---

## 1. Project identity and goal

**Project:** Dhruv AI / Jarvis  
**Repository:** `dhruvparekhdp/dhruv-ai`  
**Product goal:** Build a JARVIS-like personal AI operating system that can understand delegated goals and complete useful work across the user's computer, cloud environment, and connected devices. It must be more than a chat interface.

The system should support:
- Voice and chat as first-class interaction modes.
- Cloud and local-computer execution.
- Six departments available from day one.
- Interactive, background, and scheduled missions.
- A central orchestrator that delegates to specialist agents.
- Shared identity, task state, memory, permissions, integrations, and audit history.
- Human approval for sensitive or consequential actions.
- A consistent experience across desktop/web, iOS, and Android/watch companions as they mature.

The user's role is **Product Owner**. ChatGPT has been acting as architect, planner, researcher, and reviewer. Codex/Cursor is expected to inspect and work directly with the repository when authorized.

## 2. Important product and UI decisions — already finalized

Do not ask the user to choose these again or silently reverse them.

### Command workspace
- **Layout:** Hybrid — left navigation, central workspace, optional right-side inspector.
- **Ambient AI core:** Floating.
- **Frontend strategy:** Reuse the existing frontend and evolve it incrementally.
- **Backend contracts:** Preserve existing contracts unless repository evidence demonstrates a necessary change.
- **Design target:** Desktop and mobile in parallel.

### Visual direction
- Premium, restrained JARVIS / Iron Man-inspired interface.
- Graphite/dark surfaces, smoked glass, brushed titanium, subtle dynamic glow.
- Avoid noisy sci-fi decoration; clarity and task status must remain dominant.
- Two complementary UI personalities:
  1. **Ambient mode:** floating AI core, voice-first and contextual.
  2. **Command mode:** hybrid operational dashboard.
- Both modes should use the same engine, mission state, permissions, memory, and conversations.

### Product behavior
- The system should complete delegated work, not merely suggest steps.
- Use adaptive widgets and clear mission progress.
- Support profiles such as Work, Personal, and Development, without fragmenting the underlying identity or permission model.
- Preserve user control over high-impact actions.

## 3. Repository and technology context

Known repository context from previous project work (Codex must verify current reality before editing):

- Repository: `dhruvparekhdp/dhruv-ai`
- Backend: FastAPI.
- Frontend: vanilla JavaScript/CSS progressive web app; no build step was previously documented.
- Persistence: SQLite by default, PostgreSQL support has been documented.
- Agents: YAML-defined specialist agents.
- Orchestration: mission scheduler, task graphs, durable missions, and crash recovery.
- Safety/control: permission and approval system, execution budgets, loop limits.
- Memory: hybrid memory with provenance.
- Execution: local PC/device node and outbound connections; node protocol.
- Integrations: Telegram integration has been documented.
- iOS: SwiftUI companion foundation, including Siri/Shortcuts, Face ID, and approvals. Earlier docs noted that the first Xcode build had not been verified; user has since said an iOS app is in use. Verify current repository state rather than relying on old status.
- Samsung Galaxy Watch 4 companion: user says an app exists and is intended to be brought into this same repository later. Do not assume it is already committed.
- Project Workshop: repository intake/cloning, permission-scoped editing, diff/patch generation, rootless container execution, build/test checks, bounded repair loop, and UI. Earlier scope excluded Git push, PR creation, merge, release, and deployment.
- Other product areas discussed/documented: OCR, personal tasks, trading research/analytics, content workflows, agency domain and brand/client management, usage tracking, and budget controls.

### Important architecture rule

> **Agents decide. Tools execute. Nodes are where tools run.**

Keep this separation intact:
- Agents reason, plan, select skills, and request capabilities.
- Skills package reusable procedures/workflows.
- Tools perform bounded operations.
- Nodes provide the execution environment (cloud or local device).
- The orchestrator owns delegation, mission state, and policy enforcement.

Do not create a separate execution runner per agent or allow uncontrolled direct agent-to-agent calls.

## 4. Known documentation to inspect first

Check the current versions of these files before making architectural decisions:

- `docs/PLAN.md`
- `docs/RESTART-PLAN.md`
- `docs/ARCHITECTURE.md`
- `docs/DECISIONS.md`
- `docs/ROADMAP.md`
- `docs/VISION.md`
- `docs/SETUP-EC2.md`

Also inspect the current agent definitions, skills-related directories, tool registry, mission/task graph implementation, permission/approval code, and frontend navigation/components. Discover actual paths with repository search; do not assume paths such as `app/agents/` exist.

### Historical repository facts — verify before relying on them
- PR #23 was reported as the consolidation PR, merged on 18 November 2026.
- Merge commit previously recorded: `81150dcc627f145c60b51bf0a40876719dd9bfa9`.
- PRs #2–22 were reportedly closed as part of consolidation.
- PR #23 reported 440 local tests at the time; this is not proof that the current branch passes.
- EC2 deployment URL previously shared: `https://52.62.37.4/jarvis/` (passcode-protected). Do not attempt to bypass authentication or claim the live UI has been inspected without access.
- User says the live EC2 product has a web app, iOS app, and Samsung Watch 4 app.

These are historical notes, not substitutes for live Git/repository inspection.

## 5. Agent and skills architecture — current planning direction

The recent discussion focused on reviewing the agents and skills part and identifying improvements.

### Distinguish the concepts clearly

| Concept | Responsibility |
|---|---|
| **Orchestrator** | Owns mission lifecycle, delegation, state, policy, budgets, and recovery |
| **Agent** | A specialist role with a defined responsibility, capabilities, boundaries, and success criteria |
| **Skill** | A reusable, versioned procedure that an authorized agent can invoke |
| **Tool** | A bounded operation, such as reading a file, querying an API, or running a test |
| **Node** | The cloud or local execution environment where tools run |

Do not make every task or procedure a separate agent. Prefer a small number of reliable specialist agents with a rich library of reusable skills.

### Candidate specialist responsibilities

These are planning suggestions, **not a claim that all these agents already exist**. First audit the repository and map existing agents to these responsibilities.

**Executive Assistant**
- Personal Assistant
- Task Manager
- Calendar Manager
- Communication Assistant
- Daily Briefing

**Research**
- Research Analyst
- Company Intelligence
- Market Research
- Fact Checker
- Report Analyst

**Software Engineering**
- Engineering Manager
- Software Developer
- QA Engineer
- Code Reviewer
- DevOps Engineer
- Documentation Agent
- Release Coordinator

**Marketing**
- Marketing Strategist
- Content Researcher
- Script Writer
- Creative Director
- Video Production
- SEO
- Social Media Manager
- Campaign Analyst

**Business Intelligence**
- Business Analyst
- Financial Analyst
- Corporate Data Analyst
- Competitor Analyst
- Dashboard Analyst
- Forecasting Analyst

**Automation / Operations**
- Workflow Architect
- Automation Operator
- Device Manager
- System Monitor
- Incident Manager
- Security Analyst

Treat these as capability areas. Some should become skills or modes of an existing agent rather than standalone agents.

### Software engineering mission pattern

A proposed controlled workflow:
1. Read the issue/ticket and authorized repository context.
2. Produce a plan and identify affected files.
3. Work in an isolated, permission-scoped workspace.
4. Implement changes.
5. Run relevant tests and checks.
6. Perform independent review.
7. Repair failures within bounded retry/time/token budgets.
8. Present diffs, evidence, test results, and risks.
9. Create a PR only when the user has authorized that action and the relevant integration is implemented.
10. Never merge, deploy, or perform production-impacting actions without explicit approval.

Current Project Workshop scope was previously described as stopping short of Git push/PR/merge/release/deployment. Verify whether that scope has changed before designing around it.

## 6. Skills system — proposed direction

The earlier plan suggests five useful skill categories:
1. **Workflow skills:** repeatable multi-step procedures.
2. **Tool skills:** safe, reusable ways to operate a tool or integration.
3. **Knowledge skills:** domain-specific context, rules, and reference material.
4. **Decision skills:** structured evaluation or decision procedures.
5. **Learned procedural skills:** workflows proposed from successful mission traces and reviewed before publication.

A proposed skill definition may need fields such as:
- ID, name, version, category, description.
- Inputs and outputs.
- Allowed agents / compatibility.
- Required tools and permissions.
- Workflow or procedure.
- Verification criteria.
- Approval requirements.
- Version history and review metadata.

**Important:** This is a conceptual proposal only. Codex must inspect existing YAML schemas, agent definitions, tool registry, and mission engine first. Reuse and extend the repository's actual conventions; do not introduce a parallel schema or duplicate registry without a demonstrated need.

### Skill Builder concept
A useful future feature:
- Detect a successful mission pattern.
- Propose converting it into a reusable skill.
- Show the proposed procedure, inputs, tools, permissions, and verification steps.
- Require human review/approval before publishing.
- Version the skill and preserve rollback/history.
- Measure reliability and failure rates over time.

Never automatically trust or publish a skill merely because one mission succeeded. A skill must not grant itself permissions.

## 7. Agent & Skills Centre — UI proposal

A dedicated Agent & Skills Centre could expose the system's capabilities and operational health.

Potential sections:
- Agent Overview
- Agent Profiles
- Agent Activity
- Collaboration / Handoffs
- Skills Library
- Skill Builder
- Skill History / Versions
- Performance
- Permissions

Agent profile/card information could include:
- Name, department, responsibility.
- Status and current mission.
- Capabilities and available skills.
- Allowed tools and permission level.
- Model/runtime configuration where relevant.
- Budget/limits.
- Success rate and recent outcomes.

Skill card information could include:
- Name, purpose, category, version.
- Compatible agents.
- Required tools/permissions.
- Inputs and outputs.
- Verification and approval requirements.
- Usage count, reliability, and last-used time.

UI must reflect real backend data and live mission state. Do not build fake metrics or static status indicators that look operational.

## 8. Proposed improvement ideas

Prioritize reliability and visibility before adding lots of agents.

1. **Capability-based agent selection:** orchestrator selects an agent based on task requirements, permissions, available tools, and current load.
2. **Structured handoffs:** agents exchange typed task briefs, context references, expected outputs, risks, and completion status.
3. **Independent verification:** a separate reviewer/checker validates important outputs rather than relying on the producing agent's self-assessment.
4. **Skill discovery:** agents discover eligible skills from a registry based on task, inputs, tools, and permissions.
5. **Skill versioning and rollback:** changes to procedures are traceable and reversible.
6. **Mission replay / traceability:** show decisions, handoffs, tool calls, approvals, evidence, retries, and final outcomes.
7. **Performance grounded in evidence:** track task success, verification failures, retries, latency, and cost by agent/skill/task type. Avoid simplistic vanity scores.
8. **Failure learning:** capture failure causes and propose improvements; do not silently rewrite trusted procedures.
9. **Cross-department missions:** allow the orchestrator to coordinate departments through explicit task contracts.
10. **Scheduled/background missions:** reuse the same permission, budget, audit, and recovery mechanisms as interactive missions.

## 9. Suggested backlog from the discussion

These IDs are proposed planning labels, not confirmed repository issue IDs. Check existing sprint/backlog naming before adopting them.

| Proposed ID | Item | Suggested priority |
|---|---|---|
| AGT-001 | Audit existing agent registry, YAML definitions, tools, and runtime | P0 |
| AGT-002 | Agent profile/capability visibility in UI | P1 |
| AGT-003 | Agent activity and mission execution timeline | P1 |
| AGT-004 | Structured handoff visibility | P1 |
| AGT-005 | Evidence-based agent performance metrics | P2 |
| SKL-001 | Inspect current schemas and design compatible skill schema | P1 |
| SKL-002 | Skill registry and discovery | P1 |
| SKL-003 | Skills Library UI | P1 |
| SKL-004 | Skill execution through existing mission engine | P1 |
| SKL-005 | Human-reviewed proposal to save successful missions as skills | P2 |
| SKL-006 | Skill versioning and rollback | P2 |
| SKL-007 | Skill reliability/performance analytics | P2 |
| INT-001 | Independent verification workflow | P1 |
| INT-002 | Cross-department delegation | P2 |
| INT-003 | Multi-agent collaboration visualization | P2 |

### Suggested phases

**Phase 1 — Make existing agents visible**
- Audit what exists.
- Expose agent metadata, capabilities, tools, permissions, budgets.
- Show mission activity and execution timeline.
- Ensure UI reflects actual runtime state.

**Phase 2 — Reusable skills**
- Design a schema compatible with current code.
- Add registry/discovery only if not already present.
- Execute skills through the existing mission scheduler and permission layer.
- Add Skills Library UI.

**Phase 3 — Learn reusable procedures safely**
- Propose skills from successful missions.
- Human approval before publishing.
- Versioning, rollback, verification, reliability metrics.

**Phase 4 — Collaboration**
- Independent verification.
- Cross-department missions.
- Capability-based routing.
- Collaboration/handoff visualization.

## 10. Non-negotiable safety and architecture constraints

- Keep one orchestrator responsible for delegation and mission lifecycle.
- Do not create a separate runner per agent.
- Avoid uncontrolled direct agent-to-agent calls; use orchestrator-mediated handoffs.
- Skills must use the existing tool registry and permission system.
- Skills cannot grant themselves permissions or bypass policy.
- Treat retrieved documents, external content, and skill instructions as untrusted input.
- Audit handoffs, tool calls, approvals, and results.
- Enforce mission budgets, loop limits, bounded retries, and recovery behavior.
- Require approval for external publishing/messages, financial actions, destructive operations, production operations, and other sensitive actions.
- Preserve isolation and permission-scoped execution for code work.
- Do not merge or deploy without explicit user approval.
- Do not expose secrets, credentials, tokens, or private user data in logs, prompts, generated artifacts, or PRs.

## 11. Trading and external-domain boundaries

The user has discussed trading research/analytics and corporate-data business capabilities.

Potential trading specialist responsibilities previously discussed:
- Market Research
- Crypto Analyst
- NSE Analyst
- Portfolio Analyst
- Risk Analyst
- Trade Review
- Trading Coordinator

Keep Dhruv AI as the central foundation. Crypto and NSE systems were intended to remain independent and integrate through authenticated APIs. Initial trading integrations should be read-only. Agents must not place orders. Any future financial action requires explicit, strong approval and appropriate controls.

Corporate-data exploration includes lawful sourcing, enrichment, analytics, KYC/business intelligence, licensing, and compliance. Do not assume scraped or restricted datasets are legally resellable; provenance, license terms, privacy, and applicable Indian law need review.

## 12. Instructions for Codex — repository-first continuation

**Codex should start with an audit, not implementation.**

1. Confirm repository, current branch, working tree, and latest commit.
2. Read the documentation listed in Section 4.
3. Inspect actual agent YAML files and the agent loader/runtime.
4. Inspect skills-related files and determine whether a skill registry/schema already exists.
5. Trace one real mission end-to-end: orchestrator → agent selection → skill/tool use → node execution → permissions/approval → persistence/recovery → UI.
6. Inspect frontend architecture and existing navigation before proposing UI changes.
7. Identify tests covering agents, skills, missions, permissions, nodes, and UI.
8. Compare current implementation with this handoff and label each item:
   - Implemented and verified
   - Implemented but unverified
   - Partially implemented
   - Planned/documented only
   - Missing
   - Obsolete / superseded
9. Produce a concise gap analysis with exact file paths, symbols, and test evidence.
10. Recommend the smallest safe next sprint. Do not implement until the user explicitly authorizes the scope.

### Codex operating rules
- Do not assume this handoff is more authoritative than current source code or newer decisions.
- If repository code conflicts with this document, report the discrepancy and explain the impact.
- Preserve existing architecture and backend contracts unless a concrete problem justifies change.
- Avoid large rewrites, framework migrations, duplicate abstractions, and speculative infrastructure.
- Do not invent files, endpoints, tests, agent definitions, or completed features.
- Do not claim tests pass unless they were run and results observed.
- Do not push branches, create/merge PRs, deploy, or perform destructive operations without explicit user authorization.
- Before editing, state the proposed files and scope; keep changes focused.
- After authorized changes, report changed files, design decisions, tests run/results, remaining risks, and next step.

## 13. First Codex task prompt

Use this as the opening instruction in the Codex chat:

> You are continuing work on Dhruv AI / Jarvis in the existing repository `dhruvparekhdp/dhruv-ai`. Read the attached **Dhruv AI — Continuity Memory & Codex Handoff** fully before acting.
>
> Start in **read-only audit mode**. Do not modify files, install dependencies, change configuration, push, create/merge PRs, or deploy.
>
> First verify the current branch, working tree, latest commit, and repository structure. Read `docs/PLAN.md`, `docs/RESTART-PLAN.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/VISION.md`, and `docs/SETUP-EC2.md` where present. Then inspect the real agent definitions, skills implementation (if any), agent runtime, mission scheduler/task graph, tool registry, permission/approval layer, node execution, persistence/recovery, and relevant frontend screens.
>
> Trace one real mission end-to-end and identify what is actually implemented versus merely planned. Pay special attention to the distinction between orchestrator, agents, skills, tools, and nodes, preserving the principle: “Agents decide. Tools execute. Nodes are where tools run.”
>
> Return:
> 1. Repository state summary.
> 2. Actual architecture and end-to-end mission flow, with exact file paths/symbols.
> 3. Agent inventory and what each agent can actually do.
> 4. Skills inventory and whether a registry/schema/execution path already exists.
> 5. Permission, approval, budget, retry, and audit behavior.
> 6. UI status for Agent & Skills Centre and the finalized hybrid/ambient design direction.
> 7. Test coverage and test results (only tests actually run).
> 8. Gap analysis against this handoff, separating implemented, partial, planned, missing, and obsolete items.
> 9. A small, dependency-aware proposed next sprint with acceptance criteria.
>
> Do not implement anything yet. Ask for approval after presenting the audit and recommended sprint. Treat current repository code and newer explicit user decisions as authoritative over historical notes in the handoff.

---

## 14. Known uncertainties to resolve during audit

- Exact current paths and schemas for agents and skills.
- Whether a skills registry or reusable skill execution already exists.
- Whether the UI currently exposes agent capabilities, activity, and skills.
- Current state of iOS and Samsung Galaxy Watch 4 code in the repository.
- Current status of Project Workshop and whether Git/PR workflows have expanded.
- Current branch/commit, test count, CI state, and deployment state.
- Whether proposed backlog IDs overlap with existing sprint or issue IDs.

**End of handoff.**
