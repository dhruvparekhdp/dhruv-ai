# Domain brain roadmap

**Status:** Proposed, 1 Dec 2026. Ordering now lives in [`docs/MASTER-PLAN.md`](../MASTER-PLAN.md); this file explains the approach.  
**Owner guide:** [`../OWN-AI-OWNER-GUIDE.md`](../OWN-AI-OWNER-GUIDE.md) (why this is *your* AI, not a rented chat box) · **Chat plan:** [`ASSISTANT-CHAT-PLAN.md`](ASSISTANT-CHAT-PLAN.md)  
**Owner goal:** Dhruv-AI should answer at frontier level in Dhruv's own areas — code, agency building, content creation, e-commerce, trading, news and geopolitics — with solid general coverage of history, geography, civics, maths, science and mid-level fluency in the major languages. It does not need all of the world's knowledge.

## The approach in one paragraph

Frontier-level answers in a few domains come from four things working together, not from training a model: a **strong rented model** for reasoning, **Dhruv's own context** retrieved per question, **live sources** for anything that changes, and **tools** to act. A frontier model alone cannot know Dhruv's repos, clients, plans or devices; that is where Dhruv-AI can match or beat it. Each domain is then **measured** against a frontier baseline so "as good as frontier" is a number, not a feeling.

## What we will not do, and why

**Pruning gpt-oss-120b down to chosen topics.** Knowledge in a language model is not stored per topic; removing "medicine" or "botany" damages shared reasoning and language. gpt-oss-120b is a mixture-of-experts model (about 117B total, about 5B active per token), but its experts specialise in token patterns, not subjects. Domain expert-pruning research exists and loses quality; it is not a foundation for a personal assistant. Size is also not the cost problem: Groq already serves gpt-oss-120b quickly and cheaply, and it is Jarvis's default chat model (`GROQ_MODEL`). gpt-oss-20b exists if a lighter local model is ever needed.

**Training our way to general knowledge.** See Sprint 07's local model ownership runway. Fine-tuning teaches behaviour (style, tool use), not knowledge, and comes only after evaluation shows a gap that retrieval cannot close.

## Where each domain's quality comes from

| Domain | Primary source | Built in |
|---|---|---|
| History, geography, civics, maths, science | Model weights; `knowledge.lookup` (Wikipedia/Wikidata) for facts and citations; offline Simple English Wikipedia later | Shipped (D-042); offline in Sprint 10 |
| Major languages, mid-level | Model weights | Measured in Sprint 11 |
| News, geopolitics, world risk | Dhruv's world-news crawler (`crypto-signal-engine`, `/world`) | Sprint 08 |
| Anything on the open web, private people | SearXNG search, hardened fetch, Playwright/Chromium on the sandbox node, chosen per task | Sprint 09 |
| Trading | Existing crypto/NSE tools + world feed | Shipped + Sprint 08 |
| Code | Knowledge pack from Dhruv's repos and decision logs; node tools to run code | Sprint 10 |
| Agency, content, e-commerce | Knowledge packs from Dhruv's playbooks, past work and the `agency/` module | Sprint 10 (needs owner documents) |
| Dhruv's devices, tasks, saved facts | `devices.status`, memory, tasks | Shipped (D-041) |

## Sequence

| Sprint | Outcome | Depends on |
|---|---|---|
| [08 — Strong brain and world news](../sprints/CURSOR-SPRINT-08-STRONG-BRAIN-AND-WORLD-NEWS.md) | Escalation reaches a genuinely stronger model; chat answers "what's happening in the world / in Iran / risk today" from the crawler, with sources and freshness; the daily briefing gets a world section | Today's chat ladder (D-041, D-042) committed |
| [09 — Web search and browser](../sprints/CURSOR-SPRINT-09-WEB-SEARCH-AND-BROWSER.md) | Keyless search through self-hosted SearXNG, a hardened fetch, and Playwright/Chromium on the sandbox node; the research agent picks the method per task, all approval-gated | Sprint 08 BRN-001 |
| [10 — Knowledge packs](../sprints/CURSOR-SPRINT-10-KNOWLEDGE-PACKS.md) | Searchable, cited packs for code, trading, agency, content, e-commerce, plus offline reference | Sprint 08 BRN-001 |
| [11 — Domain evaluations and scorecard](../sprints/CURSOR-SPRINT-11-DOMAIN-EVALS-AND-SCORECARD.md) | Per-domain question sets, a frontier comparison and a scorecard; the gate for any fine-tune | Sprints 08–10 for meaningful scores; the harness can start in parallel |

Sprints 09 and 10 are independent and can run in parallel after Sprint 08's first ticket. Sprint 09 delivers Sprint 07's Stage 2 (safe web evidence); Sprint 07 otherwise remains the plan for local models (Ollama) and the personal-data pipeline. Sprint 07's repository audit predates D-041: chat now runs the assistant tool loop, not a single completion.

**No Google scraping.** Driving a browser to Google breaks its terms and gets CAPTCHAs from data-centre addresses. SearXNG asks several engines (including Google) through their normal interfaces and survives one engine blocking it. The browser is for reading and acting on pages, not for search.

## Decisions needed from Dhruv

1. **Deep model and budget.** Which stronger model may escalation use (a Gemini Pro-tier model, or another provider), and the daily spend cap for it.
2. **Crawler access.** The world endpoint is currently public over plain HTTP. Approve a shared token plus Tailscale/HTTPS (Sprint 08 BRN-003).
3. **Pack sources.** Which repos, folders and documents go into each knowledge pack, especially agency, content and e-commerce, which have no source material in this repo yet.
4. **Languages.** Decided 1 Dec 2026: English, Hindi, Gujarati, Marathi, Hinglish and Japanese.
5. **Disk for offline reference.** Roughly 1–2 GB for Simple English Wikipedia plus its index, on the host that serves Jarvis.
