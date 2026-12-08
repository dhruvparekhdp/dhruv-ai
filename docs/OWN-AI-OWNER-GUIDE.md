# Own AI owner guide — build Dhruv-AI, not a rented chat box

**Status:** 8 Dec 2026 · **Audience:** Dhruv (owner), beginners welcome  
**Companion plans:** [`MASTER-PLAN.md`](MASTER-PLAN.md) · [`brain/ASSISTANT-CHAT-PLAN.md`](brain/ASSISTANT-CHAT-PLAN.md) · [`brain/UNDERSTANDING-AND-STYLE.md`](brain/UNDERSTANDING-AND-STYLE.md) (messy chat + how you write) · [`brain/SKILLS-CATALOG.md`](brain/SKILLS-CATALOG.md) · [`brain/DOMAIN-BRAIN-ROADMAP.md`](brain/DOMAIN-BRAIN-ROADMAP.md) · [`sprints/AGENCY-AUTOMATION-SPRINT-PLAN.md`](sprints/AGENCY-AUTOMATION-SPRINT-PLAN.md)

This file is the **plain-language map** of what you are building and why it is *your* AI. Keep learning here; keep execution in sprint MDs.

---

## 1. What you said you want (locked)

| Want | Meaning in this project |
|---|---|
| No other AI’s chat box | Do **not** embed ChatGPT / Claude / Gemini web widgets, Intercom “AI”, or a white-label third-party assistant UI. Users only talk to **Dhruv-AI** (PWA, Telegram, iOS, later watch). |
| Your own AI | You own the **product**: memory, persona, tools, approvals, fleet, agency, telemetry, scorecard. The UI and the brain loop are Jarvis. |
| Skills | Capabilities proven in [`SKILLS-CATALOG.md`](brain/SKILLS-CATALOG.md) — thinking, knowing, doing, being there, getting better — not a prompt stuffed into someone else’s app. |
| Guide to the fullest | This doc + chat plan + sprint plans. You do not need a PhD in ML to steer; you need clear layers and exit tests. |

**Recorded product rule (treat as decision):**

> **D-098 · Dhruv-AI is the only assistant surface.** No third-party AI chat embed or iframe. External **inference APIs** (Groq, Gemini, later Ollama) are allowed as *engines behind* Jarvis — they never appear as a separate chat product to you or clients.

---

## 2. The one idea that clears the confusion

### Renting a *brain cell* ≠ renting the *assistant*

| Layer | Analogy | Who owns it in Dhruv-AI |
|---|---|---|
| **Inference engine** | A very smart calculator that completes text | Groq / Gemini / Ollama (swappable) |
| **Brain loop** | How you decide what to retrieve, which tool to call, when to verify | **You** — `app/agent/` |
| **Memory & vault** | Long-term notes with provenance | **You** — `app/memory/`, Sprint 51 vault |
| **Skills / tools** | Hands: search, devices, mail, social, code | **You** — `app/tools/`, agency, nodes |
| **Approvals & permissions** | “Ask before dangerous acts” | **You** — D-008, PCC |
| **Chat UI** | Face of the product | **You** — PWA / Telegram / iOS |
| **Agency Studio** | Your business OS run by the same mind | **You** — sprints 53–70 |

ChatGPT-in-a-box = they own almost everything; you type into *their* product.  
Dhruv-AI = **you own the assistant**; you may still *rent* model tokens the way you rent electricity.

You will **not** train GPT-from-scratch. Frontier knowledge lives in rented weights; **Dhruv-ness** lives in retrieval, tools, persona, and measurement ([`DOMAIN-BRAIN-ROADMAP.md`](brain/DOMAIN-BRAIN-ROADMAP.md)).

```
You ──► Dhruv-AI UI (only face)
              │
              ▼
        Brain loop (understand → assemble → tools → verify → reply)
              │
     ┌────────┼────────┬──────────┐
     ▼        ▼        ▼          ▼
  Memory   Vault    Skills     Engines
  episodes  packs   mail/social  Groq/Gemini/Ollama/echo
```

If Groq disappeared tomorrow, Jarvis still exists: echo/Ollama degrade honestly; memory and tools remain. If you only had a ChatGPT tab, *you* would have nothing portable.

---

## 3. Beginner glossary (read once)

| Term | Plain meaning |
|---|---|
| **LLM / model / engine** | Software that predicts the next words. Jarvis calls it through `app/agent/engines.py`. |
| **Prompt** | Instructions + your message + retrieved context sent to the model. |
| **Tool** | A real function Jarvis can call (search, publish, device status). Danger is gated here. |
| **Agent** | A YAML role (assistant, marketing, research) with an allowlisted tool set. Agents never call agents. |
| **Mission** | Multi-step work planned and run by `MissionScheduler` (durable, not “one chat turn”). |
| **Chat ladder** | Fast path: try tools → escalate once → or propose a mission (D-041). |
| **RAG / packs / vault** | Find *your* docs and inject them into the turn so the model does not invent Dhruv-facts. |
| **Verify** | After drafting, drop claims that no evidence supports. |
| **Scorecard** | Tests that prove quality vs a frontier baseline (Sprint 11) — feelings do not count. |
| **Fine-tune / LoRA** | Later, optional behaviour tweak — only if scorecard says retrieval/tools are not enough ([`MODEL-GATE.md`](brain/MODEL-GATE.md)). |

---

## 4. What “proper AI on its own” looks like when done

Use this as your north star. Each line maps to skills + sprints.

1. **Talks like Dhruv’s assistant** — persona file you edit (Sprint 12 / 50).  
2. **Remembers with proof** — memory + review queue; you can correct/delete (memory tools, Sprint 50/51).  
3. **Knows your work** — vault + knowledge packs for code, trading, agency, content (10, 51).  
4. **Uses tools, not vibes** — devices, web, mail, social, maths in sandbox (catalog “Doing”).  
5. **Checks itself** — verify step; cites sources; says “I don’t know” (12, 50).  
6. **Acts on machines under approval** — fleet nodes; never silent DANGEROUS (CLAUDE.md invariants).  
7. **Runs your agency** — autonomous routine, majors only (55–70).  
8. **Gets better on evidence** — scorecard, feedback, procedures (11, 18).  
9. **Works offline-ish** — Ollama/local path when you want; never pretends cloud succeeded (07, 23).  
10. **One face everywhere** — same thread web / Telegram / phone (13, 16).

If a feature only wraps another vendor’s chat UI, **reject it**. If it strengthens the loop above, **keep it**.

---

## 5. Review: where brain & assistant chat stand today

Honest snapshot (code + catalog as of Dec 2026 planning). Details: [`brain/ASSISTANT-CHAT-PLAN.md`](brain/ASSISTANT-CHAT-PLAN.md).

| Piece | Today | Gap to “own AI” |
|---|---|---|
| Chat UI (PWA) | Works — *your* UI | Keep improving Ambient/Command; never embed vendor chat |
| Assistant via `AgentRunner` | Works (D-041 ladder) | Assembler + verify still incomplete vs Sprint 50/12 |
| Engines Groq→Gemini→echo | Works | Deep model config; local-first mode polish |
| `knowledge.lookup` | Works | Offline wiki later |
| Memory store | Partial | Chat propose + review UX; categories/disputes (50) |
| Persona | Prompt string | Versioned file you own (12) |
| Verify | Missing / partial | Must land (12/50) — this is the honesty spine |
| Vault / packs | Planned / partial | 10, 51 |
| Scorecard | Missing | 11 — without it you cannot claim frontier |
| Agency in chat | Data yes, tools thin | 54 + 66 |
| Third-party chat embed | None (good) | Keep D-098 |

**Verdict:** You already chose the right architecture (own loop + tools + memory). The work left is **finishing the brain spine**, then skills — not switching to “just use ChatGPT”.

---

## 6. What to build in what order (brain-first)

Agency is valuable; **chat brain is the product spine**. Prefer this order when credits/time are tight:

```
M0 safety ─► Sprint 50 brain core ─► 51 vault
         ─► 12 persona/assembler/verify (if not absorbed by 50)
         ─► 11 scorecard (measure)
         ─► 09/10 web + packs
         ─► 13 continuity
then agency 52→70 as in AGENCY-AUTOMATION-SPRINT-PLAN.md
```

Rule of thumb: **if chat cannot ground, remember, and verify, agency autonomy will amplify mistakes.**

---

## 7. How you (owner) steer without being an ML expert

### Weekly (30–60 min)
1. Open PWA → ask 5 real questions from your life/work.  
2. Thumbs down anything wrong; note why (`inaccurate`, `forgot`, …).  
3. Review memory candidates — accept/reject.  
4. Glance scorecard when Sprint 11 exists.

### Decisions only you can make
- Passcode, Tailscale, which engines/keys, deep model daily cap.  
- Which docs enter vault/packs (agency playbooks, brand voice).  
- Meta/Google app review for social.  
- When to enable agency autonomy per brand.  
- **Never** paste client secrets into a public ChatGPT tab — put them in Jarvis secrets/vault.

### What Cursor/agents implement
Sprint tickets with tests. You review PRs; you do not need to design neural nets.

---

## 8. Anti-patterns (say no)

| Temptation | Why no |
|---|---|
| “Put ChatGPT iframe in the PWA” | Breaks D-098; you stop owning the assistant |
| “Fine-tune first” | Without scorecard + retrieval, you burn money teaching nothing durable |
| “One mega prompt with all my life” | Context rot; use memory/vault/packs |
| “Let the model call any URL / shell” | Invariants: permissions at tool boundary |
| “Simulate success when API missing” | Poisons training data and trust |
| “Train on all chats from scratch” | Out of scope (MODEL-GATE L4 not proposed) |

---

## 9. Learning path (fullest, still practical)

| Step | Do this | Stop when |
|---|---|---|
| 1 | Read this file + CLAUDE.md four layers + invariants | You can explain agents vs tools vs nodes |
| 2 | Read [`ASSISTANT-CHAT-PLAN.md`](brain/ASSISTANT-CHAT-PLAN.md) | You can draw the chat ladder |
| 3 | Skim [`SKILLS-CATALOG.md`](brain/SKILLS-CATALOG.md) Thinking + Knowing | You know what “Works” vs “Missing” means |
| 4 | Run Jarvis locally (`JARVIS_PASSCODE=dev uvicorn…`) ask “what can you do?” | You feel the product face |
| 5 | Read D-041, D-008, D-009, D-098 in DECISIONS when recorded | You know why chat is tool-based |
| 6 | Follow Sprint 50 kickoff when ready | Assembler + verify land |
| 7 | Only then deep-dive agency plan | Agency rides the same brain |

Optional later: Ollama on Lenovo (Sprint 23) so a mode exists with **zero** cloud inference.

---

## 10. MD file map (everything lives in docs)

| Topic | File |
|---|---|
| Owner north star (this) | `docs/OWN-AI-OWNER-GUIDE.md` |
| Chat/brain detail | `docs/brain/ASSISTANT-CHAT-PLAN.md` |
| Messy input + your writing style | `docs/brain/UNDERSTANDING-AND-STYLE.md` |
| Skills status | `docs/brain/SKILLS-CATALOG.md` |
| Why not train-from-scratch | `docs/brain/DOMAIN-BRAIN-ROADMAP.md` |
| Model gate | `docs/brain/MODEL-GATE.md` |
| API contract | `docs/brain/APP-CONTRACT.md` |
| Global order | `docs/MASTER-PLAN.md` |
| Sprint index | `docs/sprints/README.md` |
| Agency + tests | `docs/sprints/AGENCY-AUTOMATION-SPRINT-PLAN.md` |
| Social checklist | `docs/sprints/SOCIAL-OPS-CATALOG.md` |
| Decisions | `docs/DECISIONS.md` |

When something important is decided in chat, **write it into one of these MDs** the same day — memory for the *project*, not only for the assistant.

---

## 11. One-sentence summary

**Dhruv-AI is your assistant product (UI + brain loop + memory + skills + fleet + agency); cloud models are replaceable engines — never the product, never an embedded foreign chat box.**
