# Dhruv-AI master plan

**Status:** Source of truth from 1 Dec 2026 (updated **9 Dec 2026** — see [`PROJECT-STATUS-2026-12-09.md`](PROJECT-STATUS-2026-12-09.md) for current `main` PRs #62–#64, PR #65 wave status, and next sprints). Replaces the build order in `PLAN.md`, `RESTART-PLAN.md`, `ROADMAP.md`, the 28 Nov status report and Sprints 01–07 (see "What happened to the older plans").  
**Skills and their status:** [`docs/brain/SKILLS-CATALOG.md`](brain/SKILLS-CATALOG.md)  
**Own-AI owner guide (beginner → full):** [`docs/OWN-AI-OWNER-GUIDE.md`](OWN-AI-OWNER-GUIDE.md)  
**Assistant chat / brain detail:** [`docs/brain/ASSISTANT-CHAT-PLAN.md`](brain/ASSISTANT-CHAT-PLAN.md)  
**Agency automation + tests:** [`docs/sprints/AGENCY-AUTOMATION-SPRINT-PLAN.md`](sprints/AGENCY-AUTOMATION-SPRINT-PLAN.md)  
**Rule:** a sprint document is the executable detail; this file decides order. When a sprint ships, update the catalog's "Today" column and this file's milestone table in the same change. All lasting product decisions and plans stay in these MD files — not only in chat history.

## Goal

Dhruv-AI answers and acts at frontier level **in Dhruv's domains**: code, agency building, content creation, e-commerce, trading, news and geopolitics. It also covers history, geography, civics, maths and science solidly, and handles English, Hindi, Gujarati, Marathi, Hinglish and Japanese at a mid level. It knows Dhruv's devices, work and history. It does real work on his machines under approval. It reaches out first.

**Product identity:** Dhruv-AI is the **only** assistant surface (PWA, Telegram, iOS, …). No third-party AI chat box or iframe (D-098). Cloud models are swappable **engines**, not the product.

**Definition of "frontier-level"**, computed by the Sprint 11 scorecard, not claimed:

- Per domain, Jarvis's pass rate is within 5 points of a frontier model's, or above it, on Dhruv's reviewed question set, on two consecutive runs.
- Zero invented facts or citations in those runs.
- Every factual claim in a reply is backed by a tool result, document or page the turn actually used, or is marked as the model's own knowledge.

How this is achieved, and why it is not achieved by training our own model, is in [`docs/brain/DOMAIN-BRAIN-ROADMAP.md`](brain/DOMAIN-BRAIN-ROADMAP.md): a strong rented model, Dhruv's context retrieved per question, live sources, tools, and measurement.

## Target architecture

The four layers in `CLAUDE.md` stay: orchestration, agents, tools, nodes. The invariants stay. What changes is the chat brain loop and four supporting pieces.

```mermaid
flowchart LR
  subgraph Clients
    PWA[Web app] --- iOS[iPhone app] --- TG[Telegram] --- Watch[Watch / Android]
  end
  Clients --> Brain
  subgraph Brain[Chat brain loop]
    U[Understand] --> C[Assemble context] --> A[Answer with tools] --> V[Verify against evidence] --> R[Reply with sources]
    A -. needs more .-> E[Escalate once / propose mission / request skill]
  end
  C --> Mem[(Memory + episodes)]
  C --> Packs[(Knowledge packs)]
  C --> Persona[Persona file]
  A --> Tools
  E --> Sched[MissionScheduler]
  Sched --> Agents --> Tools
  Tools --> Nodes[Fleet nodes: shell, files, browser, python sandbox]
  Tools --> Live[Live sources: Wikipedia, world feed, SearXNG, trading engines]
  R --> Telemetry[(Telemetry + feedback)] --> Evals[Scorecard]
```

New pieces, each with its own sprint:

| Piece | Purpose | Sprint |
|---|---|---|
| Context assembler | Persona, session history, relevant memory, episodes and pack passages, each labelled with source and age | 12, 13 |
| Verify step | After drafting, drop or mark any claim that no collected evidence supports | 12 |
| Python sandbox | Exact maths and data work, run as a node tool on the sandbox machine | 12 |
| Procedures | Saved, reviewed mission recipes reused by name; each run re-checks permissions | 18 |
| Scorecard | Per-domain accuracy against a frontier baseline | 11 |

## Milestones

Each milestone has an exit test. Do not start a milestone's sprints until the previous milestone's exit test passes, except where "parallel" is stated.

| # | Milestone | Sprints | Exit test |
|---|---|---|---|
| M0 | **Safe and honest foundation** | 08: BRN-001, SKL-001, SKL-002, SKL-007, SKL-009, SKL-012 · Ops O-1, O-2 | Every audit bypass refused by a test; no false COMPLETED; every integration visible in health; backups restored once |
| M1 | **Grounded brain** | 08: remaining tickets · 12 | Chat reaches trading, todos, watchers, news and memory proposals; replies cite evidence; maths is exact; escalation labelled |
| M2 | **Knows the world and Dhruv's work** | 09 · 10 (parallel) | Research missions cite pages read; domain questions cite pack sources |
| M3 | **Measured** | 11 (harness starts during M1) | Scorecard exists for every domain with a frontier baseline |
| M4 | **Continuity and initiative** | 13 | "What did we decide last week?" works; morning brief arrives daily |
| M5 | **Hands for Dhruv's work** | 14 · 15 · 17 · 19 | A repo fix proposed with passing tests; agency, content and e-commerce cases pass; attached salary slips become a summary and a mail draft with exact figures; mail sent only on approval |
| M6 | **Everywhere** | 16 | Voice turns on iPhone and watch; one conversation thread across clients |
| M7 | **Growth** | 18 · Sprint 07 local runway | Procedures re-run reliably; fine-tune recommendation backed by scorecard evidence |

The parity target is reached domain by domain from M3 onward. The scorecard shows which domain is next to fix; that ordering wins over this table when they disagree.

## Sprints

**Run order for all 25 sprint documents** (one by one, with owner needs and estimates): [`sprints/README.md`](sprints/README.md). Sprints 12–19 below are now written in full, and Sprints 20–32 were added on 1 Dec 2026. The index supersedes the "outlined" notes in this section.

**One-go execution.** [`sprints/CURSOR-SPRINT-ALL-IN-ONE.md`](sprints/CURSOR-SPRINT-ALL-IN-ONE.md) runs everything below as 19 gated, resumable stages on one branch, ending in a review package for a single final merge. Its extra scope:
- the **UI revamp** with Ambient and Command modes (stage S10, from the Codex handoff);
- the security findings from the external review (stage S1);
- CI/CD.

Deployment is specified in [`CI-CD-EC2.md`](CI-CD-EC2.md). The sprint documents below remain the ticket-level detail it references.

### Written and ready

| Sprint | Scope |
|---|---|
| [08 — Strong brain, world news and skill fixes](sprints/CURSOR-SPRINT-08-STRONG-BRAIN-AND-WORLD-NEWS.md) | Land chat ladder; stronger escalation; world feed; fix every skill from the 1 Dec audit |
| [09 — Web search and browser](sprints/CURSOR-SPRINT-09-WEB-SEARCH-AND-BROWSER.md) | SearXNG, hardened fetch, Playwright on the sandbox node |
| [10 — Knowledge packs](sprints/CURSOR-SPRINT-10-KNOWLEDGE-PACKS.md) | Cited document packs; offline reference |
| [11 — Domain evaluations](sprints/CURSOR-SPRINT-11-DOMAIN-EVALS-AND-SCORECARD.md) | Question sets, frontier baseline, scorecard, fine-tune gate |

### Outlined, to be written when they are next

Write the detailed document only when a sprint is next. Plans written months early go stale; Sprints 01–07 show this.

**12 — Grounded answers and character**
- *From:* Sprint 04 Brain Core B1; new requirements.
- *Scope:*
  - versioned persona file Dhruv edits;
  - context assembler with per-source caps and labels;
  - verify step over collected evidence;
  - `python.run` node tool on the sandbox node (no network, time and memory caps) for maths and data;
  - remove the stale router refusals for trading and coding intents;
  - IST everywhere in replies.

**13 — Continuity and initiative**
- *From:* Sprints 04 (B3), 06; Vision Horizon 1.
- *Scope:*
  - dated episodes with nightly, idempotent consolidation linked to source turns and missions;
  - memory review queue (built on Sprint 08 SKL-004);
  - scheduled morning brief (trading, world, todos, devices, mood) delivered to Telegram and the app, never duplicated;
  - one conversation thread across clients.

**14 — Code workshop**
- *From:* `SPRINT-PROJECT-WORKSHOP.md`.
- *Scope:*
  - mission-scoped repository workspace on the sandbox node;
  - `repo.inspect`, `repo.test`, `repo.patch` (diff for review, never pushes);
  - the code knowledge pack for context;
  - coding evaluation cases must pass.

**15 — Business skills: agency, content, e-commerce**
- *From:* owner decisions on the agency module; Sprint 10 packs.
- *Scope:*
  - read-only `agency.*` tools (clients, projects, estimates, calendar), or the module retired;
  - content drafting in Dhruv's brand voice from the content pack, with drafts saved for review;
  - e-commerce SOP answers from its pack;
  - store integrations only when Dhruv names a platform.

**16 — Voice and presence**
- *From:* Sprints 02, 03; Watch4 capability map.
- *Scope:*
  - iPhone push-to-talk voice V1 (Speech framework, `AVSpeechSynthesizer`, no raw audio kept);
  - watch voice hardened;
  - Android phone client;
  - streaming replies for hands-free mode later.

**17 — Documents to action, with DocAI**
- *From:* Dhruv's OCR idea (1 Dec 2026); Sprint 05; DocAI (`~/personal/ocr`) phases P2–P4.
- *Example:* attach salary slips in Jarvis, ask for a summary and a professional mail.
- *Flow:*

| Step | Who | What happens |
|---|---|---|
| 1. Attach | Jarvis | PWA or iPhone uploads files to a new `POST /api/v1/documents`; stored privately, deleted on request |
| 2. Extract | DocAI | Fields filtered and ranked (employer, month, gross, deductions, net pay), each with confidence and page location |
| 3. Review | Dhruv | Low-confidence fields shown for a quick fix. Every correction is saved |
| 4. Compute | Jarvis, Python | Totals, month-on-month changes, averages. Exact, not model arithmetic |
| 5. Draft | AI provider | Writes the mail with **placeholders** (`{net_pay_march}`), not the numbers. Jarvis fills the figures locally, so salary values never leave the server and cannot be mis-copied |
| 6. Approve | Dhruv | Edits and accepts the draft. Copy or open-in-mail now; sending arrives with Sprint 19 |

- *Datasets for both projects*, each only with Dhruv's per-document consent, redacted, and excluded from evaluation hold-outs:
  - **DocAI** gets corrected fields as labelled examples, for its evaluation set and its P4 own-model distillation.
  - **Jarvis** gets pairs of (AI draft, Dhruv's final mail) with a rating. These teach writing style and are Sprint 11's preference data for any later fine-tune.
- *Prerequisites:*
  - DocAI's P2 extraction;
  - aligning Jarvis's OCR adapter, which expects synchronous `/v1/extract`, to DocAI's `POST /api/documents` and parse-status API;
  - provider privacy classes (BRN-008).
- Documents are `private` by default.

**19 — Mail and calendar**
- *From:* `MAIL-SERVER-PLAN.md`.
- *Scope:*
  - read and search mail;
  - send Sprint 17's drafts and replies only on approval of the exact message;
  - calendar read and create-on-approval.
- *Depends on:* the mail-server setup (self-hosted, free) and Sprint 08's approval batches.

**18 — Growth**
- *From:* Vision Horizons 2–3; Sprint 07 runway.
- *Scope:*
  - procedures saved from reviewed successful missions;
  - local model benchmark on the home host;
  - execute the Sprint 11 fine-tune gate only if its conditions hold.

### Operations track (parallel, small tickets)

| Ticket | Scope | Source |
|---|---|---|
| O-1 | Scheduler on and verified on the live host; Telegram bot configured; reminder round-trip tested | 28 Nov status, `PLAN.md` P0–P1 |
| O-2 | Automated database and encryption-key backups; one restore drill recorded | 28 Nov status |
| O-3 | Stable hostname, deploy with health gate and rollback | 28 Nov status |
| O-4 | Mission resume after restart; approvals decided after a restart still continue; node loss reschedules | 28 Nov status, Sprint 04 hardening |
| O-5 | Monitoring: uptime, stale feeds, missed jobs, provider failures, disk, backup age | 28 Nov status |
| O-6 | Hosting and database consolidation per decisions 1–2 below | `SELF-HOSTED-DATA-PLATFORM-PLAN.md` |
| O-7 | Split `app/main.py` (about 1,700 lines) into routers by tag; no behaviour change | Sprint 04 hardening |

## Decisions

| # | Decision | Outcome (1 Dec 2026) |
|---|---|---|
| 1 | **Host** | **Decided:** EC2 until the home full-time server is set up and passes O-1 to O-5. Then move and update `CLAUDE.md` (D-027 says home host) |
| 2 | **Database** | **Decided:** Neon for now, free tiers only. Any additional database must also be free tier; see "Free-tier limits" |
| 3 | **Models** | **Decided:** Groq and Gemini are the frontier providers. OpenRouter and Hugging Face Spaces are added as extra free providers; see "Providers" |
| 4 | **World feed access** | **Decided:** token plus Tailscale (Sprint 08 BRN-003) |
| 5 | **Todos vs work tasks** | **Decided:** merge into todos, keeping recurrence from work tasks |
| 6 | **OCR** | **Decided:** integrate DocAI with Jarvis as a two-way dataset loop (Sprint 17) |
| 7 | **Agency module** | **Decided:** keep; read-only tools in Sprint 15 |
| 8 | **Direct node commands**: the Fleet panel's "run on a machine" path, which skips approval cards because Dhruv himself is asking | **Decided:** keep it, but only after SKL-001 makes the node itself safe. Log every call, and require a confirm step for delete and overwrite (SKL-001) |
| 9 | **Languages** Jarvis must speak well and be tested in | **Decided:** English, Hindi, Gujarati, Marathi, Hinglish and Japanese (Sprint 11 language sets) |
| 10 | **Mail timing** | **Decided:** drafts with Sprint 17 (no mail server needed); sending from Dhruv's own address in Sprint 19 |

## Providers

Jarvis already supports any OpenAI-compatible provider through Settings (`OpenAICompatibleEngine`, stored encrypted by `provider_secrets`). OpenRouter needs no new code. A Hugging Face Space qualifies if it exposes `/v1/chat/completions`, as the crypto engine's Space does.

| Role | Provider | Why |
|---|---|---|
| Fast chat and tools | Groq, `openai/gpt-oss-120b` | Fast, strong tool calling; already the default |
| Deep reasoning (escalation) | Gemini, strongest model the key's tier allows | Separate from fast chat; capped per day (BRN-002) |
| Fallback | OpenRouter free models, then Ollama on the home server later | Keeps chat alive when a free quota runs out |
| Specialised tasks | Hugging Face Spaces (classification, embeddings) | Free, already used by the crypto engine |

**Privacy class per provider (Sprint 08 BRN-008).** Some free endpoints may keep prompts for training. Each provider gets a class: `private-ok` or `public-only`. Turns that carry private memory, private packs or document fields are never routed to a `public-only` provider. If no `private-ok` provider is available, Jarvis says so instead of quietly falling back.

## Free-tier limits

Everything runs on free tiers until the home server is live.

- **EC2.** One host runs the app, SQLite files and the scheduler. Disk is the constraint: the offline Wikipedia reference pack (1–2 GB) waits for the home server unless EC2 disk has room after a check.
- **Neon.** Memory and operational state stay well under the free storage limit. Knowledge packs, world snapshots and evaluation runs go to SQLite on EC2, not Neon, so Neon never fills.
- **No new database type is needed.** Full-text search is built into SQLite and Postgres (Sprint 10). Vectors reuse the existing local embeddings. A separate vector database is planned only if Sprint 10's measured latency fails.
- **Provider quotas.** Free tiers rate-limit. The fallback chain plus per-provider caps (BRN-002, BRN-008) keep Jarvis answering, and it reports which provider answered.

## What happened to the older plans

| Document | Now |
|---|---|
| `VISION.md` | **Kept** as the north star; its seven properties map onto the catalog |
| `PLAN.md`, `RESTART-PLAN.md`, `ROADMAP.md` | **Superseded** for ordering; kept as history. RESTART-PLAN's "no Ollama" is wrong (an Ollama engine exists) |
| `PHASE-STATUS-AND-REAL-WORLD-READINESS-2026-11-28.md` | **Absorbed**: safety items → Sprint 08; operations → O-1 to O-5; voice → Sprint 16 |
| Sprint 01 (safety, portfolio chat) | **Absorbed** into Sprint 08 (SKL-001, SKL-002, SKL-003) |
| Sprint 02 (iPhone voice) | **Moved** to Sprint 16 |
| Sprint 03 (brain + Android) | **Split**: continuity shipped; Android → Sprint 16 |
| Sprint 04 Brain Core | **Split**: context, persona → 12; memory review → 08 SKL-004 and 13; episodes → 13; evaluation → 11 |
| Sprint 04 Hardening | **Split**: security → 08; recovery → O-4; `main.py` split → O-7; briefing → 13 |
| Sprint 05 (OCR) | **Moved** to Sprint 17 (documents to action, with DocAI) |
| Sprint 06 (continuity, daily use) | **Split**: memory proposals → 08; morning brief → 13 |
| Sprint 07 (local-first) | **Split**: SearXNG → 09; evaluation → 11; local model and data pipeline → 18 |
| `SPRINT-PROJECT-WORKSHOP.md` | **Moved** to Sprint 14 |
| `MAIL-SERVER-PLAN.md` | **Moved** to Sprint 19 |
| Data platform, Neon, RDS plans | **Operations** O-6, pending decisions 1–2 |
| `WATCH4-JARVIS-CAPABILITY-MAP.md` | **Moved** to Sprint 16 |
| `docs/brain/PLAN.md` | **Kept** as brain design principles; its delivery order is replaced by this file |

## Working rules

- Read `docs/DECISIONS.md` before changing architecture; record new decisions there before shipping.
- Never reset, clean or switch the dirty checkout; land work through reviewable branches.
- Every storage change passes on SQLite and Postgres.
- Production deploys are owner actions, never part of a sprint.
- Nothing is called done until a test or a live smoke run shows it; update the catalog in the same change.
- New capability never ships ahead of the trust rows in the catalog.

## Timeline

**Assumed pace:** about 4 engineering days of output a week. Coding agents write most of the code; Dhruv reviews, tests on devices and makes decisions. Total scope is about 105–160 engineering days, including Sprint 17 (DocAI) and Sprint 19 (mail).

| Milestone | Target window | What Dhruv can do at the end |
|---|---|---|
| M0 Safe and honest | 1 Dec – 19 Dec 2026 | Use the fleet without shell or fetch holes; trust that "completed" means done |
| M1 Grounded brain | 22 Dec 2026 – 6 Feb 2027 | **Daily driver:** chat reads trading, todos, news, devices and memory; answers cite sources; exact maths |
| M2 Knows the world and your work | 9 Feb – 20 Mar 2027 | Research anyone or anything public with citations; ask about your own code and business documents |
| M3 Measured | 23 Mar – 10 Apr 2027 | **First honest frontier comparison**, per domain |
| M4 Continuity | 13 Apr – 8 May 2027 | "What did we decide last week?"; morning brief daily |
| M5 Hands for your work | 11 May – 30 Jul 2027 | Code fixes, agency, content and e-commerce skills, salary-slip summaries and mail drafts, sending on approval |
| M6 Everywhere | 2 Aug – 10 Sep 2027 | Voice on iPhone and watch, Android client, one conversation everywhere |
| M7 Growth | 13 Sep – 8 Oct 2027 | Saved procedures; fine-tune decision backed by evidence |

**Full planned scope:** about October 2027 at this pace. At 2 days a week it slips to mid-2028. At 6 days a week it is about June 2027.

**What moves the dates:**
- Parity work after M3. Each domain below the frontier bar adds fix-and-measure rounds.
- The external repositories: crypto engine trading-v1 routes, world feed, DocAI P2.
- iOS signing and device testing.
- The home server move (O-6).
- Free-tier quota limits.
- Holidays: December is assumed light.

Sprints 12–19 are written in full only when next, so estimates firm up one sprint ahead. Revise this table at each milestone exit.
