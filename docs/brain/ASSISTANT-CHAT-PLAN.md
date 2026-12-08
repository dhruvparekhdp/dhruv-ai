# Assistant chat & brain — detailed plan and review

**Status:** 8 Dec 2026 · **Owner guide:** [`../OWN-AI-OWNER-GUIDE.md`](../OWN-AI-OWNER-GUIDE.md)  
**Messy chat / style:** [`UNDERSTANDING-AND-STYLE.md`](UNDERSTANDING-AND-STYLE.md)  
**Executable sprints:** 50 (brain core), 12 (grounded answers), 08 (ladder/world), 51 (vault), 11 (scorecard), 13 (continuity), 66 (agency uses same brain)  
**Contract:** [`APP-CONTRACT.md`](APP-CONTRACT.md) · **Skills:** [`SKILLS-CATALOG.md`](SKILLS-CATALOG.md)

This is the **product design for chat**: the only place humans talk to Dhruv-AI. It is not a wrapper around another assistant’s UI.

---

## 1. Product rule

- **One assistant:** Dhruv-AI (D-098).  
- **Surfaces:** PWA Command/Ambient, Telegram, iOS (later watch/Android). Same server brain.  
- **Engines behind the curtain:** Groq → Gemini → echo (and later Ollama). Users never “open Groq chat”.  
- **Chat is tool-using** (D-041): `AgentRunner` + assistant YAML + ladder — not a single raw completion for consequential work.

---

## 2. Target brain loop (every turn)

```
User message
    → Understand (intent / mode: fast | research | local)
    → Assemble context
         persona (versioned)
         + session turns (bounded)
         + memory / episodes (scoped, labelled)
         + vault / pack hits (cited)
         + device / agency pack when relevant (66)
    → Answer with tools (allowlisted)
    → Verify draft against evidence collected this turn
    → Reply with sources + metadata (route, escalated?, truncated?)
    → Optional: memory candidate, skill request, mission propose
```

**Escalate once** to deep model when hard; never agent→agent recursion.  
**Missions** for multi-step work; chat stays snappy for “hi” and single-tool asks.

---

## 3. Architecture map (code → meaning)

| Concern | Lives in | Chat’s job |
|---|---|---|
| HTTP chat | `app/main.py` routes, `POST /api/v1/command` | Session-bound; no client-sent fake history |
| Orchestrate turn | `app/agent/orchestrator.py` | Wire ladder |
| Engines | `app/agent/engines.py` | Groq/Gemini/echo/tool-calling |
| Assistant definition | `app/agents/definitions/assistant.yaml` | Tool allowlist + character base |
| Runner | `app/agents/runner.py` | Generic tool loop |
| Intent router | `app/agent/router.py` | Word-boundary intents (keep honest) |
| Memory | `app/memory/` | Tool + search; never silent global buffer |
| Knowledge | `app/tools/cloud/knowledge.py` | Wikipedia/Wikidata allowlist |
| Escalation | `app/tools/cloud/escalation.py` | Mission / skill / deep |
| Telemetry | `app/core/telemetry.py` | Flywheel for evals |
| UI | `app/static/` | *Your* chat box only |

---

## 4. Review — current vs target

### 4.1 Works today
- Passcode-gated PWA chat.  
- Assistant tool loop (devices, knowledge, escalate ladder).  
- Engine fallback chain including honest echo.  
- Session continuity within chat.  
- Telegram path for chat/commands (live verify still owner).  
- Memory **store** and hybrid search exist (chat write path incomplete).

### 4.2 Partial / painful
| Gap | User-visible symptom | Close with |
|---|---|---|
| No full assembler | Answers miss obvious memories/docs | Sprint **50** / 12 |
| Weak/missing verify | Confident wrong facts | **50** / 12 |
| Persona in prompt only | Tone drifts; hard to edit | **12** + vault |
| Memory propose UX | “Remember that” unreliable | **50** + APP-CONTRACT candidates |
| Stale router refusals | “Trading/coding not built” when tools exist | **08** skill fixes |
| Deep model mis-tiered | Escalation not smarter | **50** D-063 `JARVIS_DEEP_*` |
| No scorecard | Cannot prove quality | **11** |
| Agency not in chat | “What’s due for brand X?” fails | **54** + **66** |

### 4.3 Must never regress
- No vendor chat embed.  
- DANGEROUS/external park for approval (except narrow D-042 knowledge).  
- Unconfigured tools say unavailable.  
- Brand isolation when agency tools land.

---

## 5. Chat modes (owner-facing)

| Mode | Behaviour | When to use |
|---|---|---|
| **fast** (default) | Cloud chain + tools | Daily |
| **research** | Prefer deeper retrieval / escalate more willingly | Hard questions |
| **local** | No Groq/Gemini — Ollama or echo | Privacy / offline drill |

UI must show `route` and whether escalation ran (APP-CONTRACT fields).

---

## 6. Context assembler — what goes in (caps)

Target budget (tune in Sprint 50; numbers illustrative):

| Slice | Cap | Label in prompt |
|---|---|---|
| Persona | full file | `persona@vN` |
| Recent turns | last K | `session` |
| Memory hits | top M, with age | `memory` fenced |
| Episodes | top E | `episode` |
| Vault/pack | top P passages | `source:path` |
| Tool results this turn | as collected | `evidence` |
| Agency pack | when brand in context | `agency` (66) |

**Mixing voices forbidden:** personal persona XOR client brand voice (D-074 / 61).

---

## 7. Verify step — acceptance bar

Before send:

1. List factual claims (numbers, dates, “X said”, URLs).  
2. Each must match a tool/doc/page from **this turn** or be marked *model belief*.  
3. Unsupported → strip or rewrite to abstain.  
4. Maths → must come from `math.run` / `python.run`, not mental arithmetic.

**Test:** scripted engine invents “revenue up 40%” with no metric → reply must not contain 40%.

---

## 8. Memory plan (chat-facing)

| Flow | Behaviour |
|---|---|
| User: “remember …” | Create **candidate**, not silent fact (APP-CONTRACT) |
| Review UI | Accept / correct / reject / delete |
| Retrieval | Default user+project; never leak mission scratch |
| Agency events | Candidates with `source=agency_ops` (66) — still reviewable |
| Disputes | `disputed` status when contradictions (50) |

Owner habit: weekly candidate review = you teaching Dhruv-AI safely.

---

## 9. Assistant tool allowlist (target)

**Always on chat assistant (READ-leaning):**  
`memory.search`, `memory.propose`, `vault.search`, `knowledge.lookup`, `devices.status`, `web.search`, `web.fetch` (policy), `news.*` when live, `math.run`, `brain.escalate`, agency **read** tools when 54 lands.

**Not on assistant (executor only / missions / grants):**  
`social.publish`, `mail.send`, `shell.exec`, ads apply, portal mutate — unless parked approval or Sprint 55 grant path.

Mood endpoint stays a plain completion (lightweight); it is not the “real” assistant.

---

## 10. UI requirements (your chat box)

| Must show | Why |
|---|---|
| Sources / evidence links | Trust |
| Provider/route honesty | Know when echo/local |
| Escalation label | Cost + quality |
| Pending approvals | HITL |
| Memory candidate toast | Teaching loop |
| Skills / agents centre | Discoverability (Sprint 22) |
| **No** “Open in ChatGPT” | D-098 |

Ambient mode = presence; Command mode = inspector + tools. Both talk to the **same** `/command` brain.

---

## 11. Evaluation (prove it is *your* AI quality)

Sprint **11** cases, grouped:

1. Continuity (“what did I say earlier”)  
2. Memory accept/recall  
3. Abstention / no invented citation  
4. Maths exact  
5. Domain packs (code, trading, agency)  
6. Device awareness  
7. Language mid-level (en/hi/gu/mr/ja)  
8. Escalation improves hard item once  

Exit: scorecard within 5 pts of frontier on *your* questions, zero invented facts — MASTER-PLAN definition.

---

## 12. Test matrix (chat/brain)

| ID | Layer | Case |
|---|---|---|
| CH-U1 | U | Assembler respects caps; labels present |
| CH-U2 | U | Verify strips unsupported number |
| CH-I1 | I | `/command` session isolation |
| CH-I2 | I | Memory candidate create + accept both DBs |
| CH-E1 | E | Tool path: devices.status → cited in reply |
| CH-E2 | E | knowledge.lookup → citation |
| CH-E3 | E | Escalate once; second escalate refused |
| CH-E4 | E | local mode never calls Groq/Gemini |
| CH-N1 | I | Mission-scoped memory not in default search |
| CH-N2 | E | Echo engine announces fallback (no fake tools) |
| CH-P1 | P | UI shows sources; no third-party frame |
| CH-L1 | L | [OWNER] live Groq+Gemini smoke |

Agency chat cases live in Sprint 66/70 matrices; they reuse this assembler.

---

## 13. Sprint mapping (chat-only critical path)

| Order | Sprint | Chat outcome |
|---|---|---|
| 1 | 08 remaining | Honest intents; world news in chat |
| 2 | **50** | Assembler, verify, deep model, memory v2, episode recall |
| 3 | **51** | Vault grounding |
| 4 | **12** (if anything left after 50) | Persona file polish |
| 5 | **11** | Scorecard |
| 6 | 09 / 10 | Web + packs |
| 7 | 13 | Cross-device thread + brief |
| 8 | 66 | Agency questions use same brain |
| 9 | 22 UI | Best-in-class *your* chat UX |

Do not prioritize embedding any external assistant. Do prioritize 50 → 51 → 11.

---

## 14. Owner checklist — “is chat ready?”

- [ ] I only chat in Dhruv-AI surfaces  
- [ ] Persona file exists and sounds like me  
- [ ] “Remember that” → candidate → I accept  
- [ ] Wrong math cannot slip without `math.run`  
- [ ] Hard question shows escalation label  
- [ ] Offline/local mode tested once  
- [ ] Scorecard run at least once on my questions  
- [ ] Agency question cites brand pack, not another client  

---

## 15. Kickoff when implementing brain next

Use Sprint 50’s kickoff prompt; additionally enforce:

1. Record D-098 (no third-party chat embed) and D-063 (deep model) in `DECISIONS.md`.  
2. Every new chat feature adds rows to the test matrix above.  
3. Update [`SKILLS-CATALOG.md`](SKILLS-CATALOG.md) “Today” when a skill moves to Works with evidence.
