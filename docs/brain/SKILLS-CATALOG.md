# Must-have skills

**Status:** 1 Dec 2026. Each "Today" cell was checked against code or a live test on this date (see Sprint 08, Part B).  
**Plan:** [`docs/MASTER-PLAN.md`](../MASTER-PLAN.md) orders this work into milestones.  
**Own AI guide:** [`docs/OWN-AI-OWNER-GUIDE.md`](../OWN-AI-OWNER-GUIDE.md) · **Chat/brain plan:** [`ASSISTANT-CHAT-PLAN.md`](ASSISTANT-CHAT-PLAN.md)

The aim is frontier-level skill and accuracy **in Dhruv's domains**. A skill counts as frontier-level only when its accuracy measure (last column) meets the bar in the Sprint 11 scorecard. "The code exists" is not the bar.

Status key: **Works**, verified working. **Partial**, works with a known gap. **Broken**, exists but fails in real use. **Missing**, not built.

## How Jarvis reaches frontier accuracy

Frontier chat products get accuracy from five habits, and Jarvis needs all five as architecture, not prompt wording:

1. **Ground every factual claim.** Facts come from a tool result, a retrieved document or a cited page. If none supports a claim, Jarvis says it does not know.
2. **Use code for maths and data.** Arithmetic, conversions, tables and statistics run in Python, not in the model's head.
3. **Check before answering.** A verify step compares the draft against the evidence the turn actually collected and removes unsupported claims.
4. **Think harder only when needed.** One bounded escalation to a stronger model for hard reasoning; fast model for the rest.
5. **Measure.** Per-domain question sets scored against a frontier baseline, with zero tolerance for invented facts.

## 1. Thinking

| Skill | Frontier-level means | Today | Gap | Accuracy measure |
|---|---|---|---|---|
| Conversation continuity | Follow-ups work within a session and across devices | **Works**: bounded session history in chat | One thread across web, iOS, Telegram and watch | Continuity eval cases pass |
| Character | Same tone and values every time; disagrees with reasons | **Missing**: style lives in a prompt string | Versioned persona file Dhruv edits | Owner rating on persona cases |
| Reasoning escalation | Hard questions reach a genuinely stronger model, once | **Partial**: `brain.escalate` exists; deep model is `gemini-3.5-flash-lite`, likely weaker than the fast model | Separate deep model, cap, visible label | Deep-escalation cases beat fast-only |
| Planning | Goals split into sensible tasks for the right agents | **Partial**: planner exists; untested with a real model locally; echo fallback marks missions COMPLETED | Mission honesty; planner evaluation | Planner cases: correct agent per task |
| Answer verification | Unsupported claims removed before replying | **Missing** | Verify step over collected evidence | Unsupported-claim rate on eval runs |
| Honesty and abstention | Says "I don't know", proposes research or files a skill request | **Partial**: ladder, low-confidence lookup, skill requests. Router still appends "not built" for trading and coding intents | Remove stale intent refusals; verification | Zero invented facts or citations |
| Maths and data | Exact arithmetic, finance maths, tables | **Missing**: model arithmetic only | Python execution in the sandbox | Numeric cases exact |
| Languages | Mid-level English, Hindi, Gujarati, Marathi, Hinglish and Japanese | **Partial**: model-native, never measured | Language eval set | Same-language, same-script replies |

## 2. Knowing

| Skill | Frontier-level means | Today | Gap | Accuracy measure |
|---|---|---|---|---|
| Personal memory | Remembers what Dhruv tells it, with source, editable | **Partial**: store, hybrid search, API work; chat cannot save; no review queue | Chat proposals with review | Recall of accepted facts across sessions |
| Episodic memory | "What did we decide last week?" | **Missing** | Dated episodes, nightly consolidation | Episode recall cases |
| General reference | People, roles, places, concepts with citations | **Works**: `knowledge.lookup` (Wikipedia/Wikidata) | Offline copy for outages | Reference cases cited and correct |
| Domain knowledge | Deep answers about Dhruv's code, trading, agency, content, e-commerce | **Missing** | Knowledge packs | Domain parity vs frontier |
| World news and risk | Today's events by country, with sources and feed age | **Broken link**: crawler works, Jarvis not connected; feed is 97% BBC | Secured feed, `news.world`, source diversity | News cases cite events and feed time |
| Web research | Finds and reads any public page, cited | **Partial**: fetch works after approval but lacks a private-address guard; search needs a paid key | SSRF guard, SearXNG, browser | Research cases: every claim has a URL read |
| Documents to action | Reads salary slips, statements, receipts; computes exact figures; drafts mail | **Broken**: OCR not configured; host-path only; adapter does not match DocAI's API | DocAI integration, upload path, placeholder drafting (Sprint 17) | Field accuracy; figures in drafts match the documents exactly |

## 3. Doing

| Skill | Frontier-level means | Today | Gap | Accuracy measure |
|---|---|---|---|---|
| Device awareness | Knows phone and machine state, and its age | **Works**: `devices.status` | Watch and Android phone reports | Device cases |
| Machine control | Runs approved commands and file work on the fleet, safely | **Broken (unsafe)**: shell chaining and no default allowlist; relative paths fail | Safe argv execution, path fixes, overwrite approval | Bypass tests refuse; task success rate |
| Code workshop | Inspects a repo, runs tests, proposes a patch in a sandbox | **Missing** | Workspace, sandbox runner, patch review | Coding cases: tests pass after patch |
| Browser | Reads JavaScript pages; acts on sites with approval | **Missing** | Playwright on the sandbox node | Read success rate; zero unapproved actions |
| Todos and reminders | "Remind me at 6", "what's next?" from any channel | **Partial**: API, Telegram reminders; not reachable from chat; two task systems | Chat tools; one task model | Reminder fires at the stated IST time |
| Monitoring | Watches sites and services, alerts on change | **Partial**: watchers from environment variables only | API, chat status | Missed-alert rate |
| Mail and calendar | Reads, drafts, sends on approval | **Missing** | Self-hosted mail plan; calendar source | Draft quality; zero unapproved sends |
| Trading and portfolio | Read-only answers about positions, signals and P&L, per currency | **Broken**: live engine lacks the trading-v1 routes; every read needs approval; chat cannot reach it | Engine routes, read policy, chat path | Trading cases match engine data and as-of time |
| Agency operations | Clients, projects, estimates, content calendar | **Missing link**: module exists, no agent reaches it | Read tools or retire | Agency cases |
| Content creation | On-brand drafts from Dhruv's own voice and examples | **Partial**: model writing only | Content pack, brand voice in persona | Owner acceptance rate of drafts |
| E-commerce operations | Store SOPs, product, supplier and order questions | **Missing** | Pack, then store integrations if wanted | E-commerce cases |

## 4. Being there

| Skill | Frontier-level means | Today | Gap | Accuracy measure |
|---|---|---|---|---|
| Web and PWA | Fast chat with provider, model and tools shown | **Works** | Escalation label; skill and knowledge panels | — |
| Telegram | Chat, commands, approvals | **Works** in code; live setup unverified | Verify on the host | Round-trip test |
| iPhone | Native app, then push-to-talk voice | **Partial**: app source, device reports; no voice; build unverified | Voice V1 | Voice turn success, latency |
| Android phone | Voice client and phone node | **Missing** (watch app only) | Phone app | — |
| Galaxy Watch4 | Standalone voice chat; later health signals | **Partial**: voice shell and TTS | Sensors and tiles | — |
| Initiative | Morning brief, alerts, reminders without being asked | **Partial**: briefing written but never scheduled; scheduler was off on the live host (28 Nov) | Schedule the brief; world section | Brief delivered daily, on time |

## 5. Getting better

| Skill | Frontier-level means | Today | Gap | Accuracy measure |
|---|---|---|---|---|
| Feedback | Thumbs and corrections that change behaviour | **Partial**: thumbs and telemetry export | Correction reasons | Eval delta after fixes |
| Evaluation | Per-domain scorecard against a frontier baseline | **Missing** | Sprint 11 | The scorecard itself |
| Procedures (saved skills) | A mission that worked is saved and re-run by name | **Missing** (skill requests are logged) | Reviewed procedure store | Re-run success rate |
| Local model and fine-tuning | Offline fallback; LoRA only when evaluation shows a behaviour gap | **Partial**: Ollama engine; no gate run | Sprint 07 runway, Sprint 11 gate | Held-out parity |

## 6. Trust (non-negotiable before more reach)

| Skill | Must hold | Today |
|---|---|---|
| Execution boundary | No command or file action outside approval and allowlists | **Broken**: shell chaining; direct node dispatch skips the permission check |
| Network boundary | No request to private or metadata addresses | **Broken**: fetch has no guard on an EC2 host |
| Approvals | Exact-action, single-use, expiring | **Works** (D-034) |
| Budgets | Spend caps per provider and per escalation | **Partial**: per-agent and daily ledger; no deep-model cap |
| Health and operations | Every integration visible; backups restorable; scheduler on | **Partial**: integrations missing from health; backups and restore unverified |
