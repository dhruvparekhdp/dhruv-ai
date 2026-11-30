# Cursor Sprint 08 — Strong Brain and World News

**Status:** Proposed, 1 Dec 2026  
**Roadmap:** [`docs/brain/DOMAIN-BRAIN-ROADMAP.md`](../brain/DOMAIN-BRAIN-ROADMAP.md)  
**Estimate:** Part A 6–9 engineering days; Part B 9–13 days. Three repositories: this one, `crypto-signal-engine` and `nse`. Split into two PRs or more per part.  
**Purpose:** Part A makes "more brain" reach a genuinely stronger model, and lets Jarvis answer news, geopolitics and world-risk questions from Dhruv's world-news crawler, with sources and freshness, in chat and in the daily briefing. Part B fixes what the 1 Dec skill audit found: the existing tools, agents and subsystems, tested one by one.

**Order:** BRN-001 first. Then the two critical security fixes, SKL-001 and SKL-002, before any other work widens what agents can do. Then the rest of Part A and Part B.

## Starting point (verified 1 Dec 2026)

**Jarvis (`dhruv-ai`, this repo).** Uncommitted on branch `review/all-open-prs`:

- Chat runs the `assistant` agent through `AgentRunner` with read-only tools (D-041). The escalation ladder is `knowledge.lookup` → `brain.escalate` → `missions.propose` → `skills.request`.
- `knowledge.lookup` reads fixed Wikipedia/Wikidata endpoints without approval (D-042).
- Full suite at last run: 456 passed; the only failure was the lint baseline, since fixed.

Models are set in `app/core/config.py`:

- Fast chat uses `GROQ_MODEL`, default `openai/gpt-oss-120b`.
- The "deep" chain prefers Gemini, using `GEMINI_MODEL`, default `gemini-3.5-flash-lite`, which looks like the lightest tier. As configured, `brain.escalate` may be a step *down* from gpt-oss-120b.

**World crawler (`~/personal/Tennis-bet/crypto-signal-engine`).** The `/world` page reads `GET /api/portal/world` (`scheduler/news_portal_api.py`, `api_portal_world`). The response has these fields:

- `events[]`: each has `id, title, type, level 1–5, status open|resolved, at, source, url, countries[]`.
- `heat`: a 0–1 score per country, computed from the severity of open events.
- `ticker[]`: prediction-market odds, DeFi TVL, liquidations and prices.
- `open` (count of open events) and `generated_at`.

A live sample on 1 Dec 2026 returned 65 events. Findings that matter for this sprint:

| Finding | Value | Consequence |
|---|---|---|
| Source diversity | 63 of 65 events from BBC World, 2 from ECB press | One outlet's framing; thin coverage of India and Asia |
| Classification | 58 of 65 typed `other`; 56 at level 1 | Risk and heat signal comes from very few events |
| Country tagging | 19 of 65 events have any country; heat had 4 entries (RU, UA, EU, CH) | The heat map mostly shows what BBC tagged, not the world |
| GDELT | Collector exists (`Gdelt15mCollector`) but no GDELT-sourced events appear | Either off, failing, or filtered; investigate |
| Access | Public IP, port 8080, plain HTTP, no token check on the endpoint | Anyone can read it; Jarvis must not depend on it in this form |

Jarvis is the control plane for Dhruv's machines and must not host other projects (D-028). **The crawler stays in its repo. Jarvis consumes it through a versioned, authenticated API.**

## Part A — Strong brain and world news

### BRN-001 — Land today's chat ladder

Commit D-041 and D-042 work as one reviewable change. That covers the device tool, the chat agent loop, the escalation tools, the skill-request store and API, the Wikipedia lookup, the tests and the decision records. Follow the repo's branch rules from Sprint 07 Stage 0. Do not reset or bulk-clean the dirty tree.

Then run a live smoke test against a staging instance with a real Groq key. Record each reply's provider, model and tools used.

| Prompt | Expected |
|---|---|
| "What's my iPhone battery?" (after an iOS check-in) | Calls `devices.status`, reports the reading and its age |
| "Who is Narendra Modi, India?" | `knowledge.lookup`; Prime Minister of India, what a PM does, Wikipedia link |
| "Who is Sundar Pichai?" | CEO role explained, with a link |
| "Who is Dhruv Atul Parekh, Mumbai?" | No lookalike article; proposes a research mission, which appears in Missions |
| "Read my Gmail" | Files a `gmail_read` skill request, visible at `GET /api/v1/skill-requests` |
| "hi" | One model round, no tools, no mission |

**Acceptance:** CI green on SQLite and Postgres. Every smoke row matches. Any mismatch is filed with the exact prompt and reply, not patched by editing the prompt until it passes once.

### BRN-002 — Escalation reaches a stronger model

1. **Configure deep separately.** Split the "deep" model from the Gemini fallback model: add `DEEP_PROVIDER` and `DEEP_MODEL` settings. Default to the current behaviour so nothing changes without configuration.
2. **Validate model IDs at startup.** Check each configured model against the provider's list-models endpoint. Log a clear warning when a model ID is unknown, and never silently substitute another model.
3. **Refuse a pointless escalation.** If the deep chain resolves to the same model as the fast chain, `brain.escalate` must say so in the run's reasoning. It must not pretend a stronger model answered.
4. **Show which model answered.** Chat replies in the PWA and iOS show the provider, the model, and an "escalated" marker when the deep run answered. The API already returns `provider` and `model`. Add `escalated: bool` to `/api/v1/command`.
5. **Separate budget for escalation.** Give deep calls their own daily cap through the existing usage ledger. When the cap is reached, chat answers on the fast model and says so.

**Acceptance:**
- A unit test covers the "same model" refusal.
- A unit test shows the daily cap stopping deep calls.
- A smoke test shows a deep reply labelled with the configured model.

**Owner input:** which model and cap (roadmap decision 1).

### BRN-003 — Secure, versioned world feed (crawler repo)

In `crypto-signal-engine`:

1. **Add a versioned endpoint.** Add `GET /api/feed/world/v1` that returns Jarvis's adapter envelope: `{"data": {...}, "data_as_of": ISO-8601, "stale": bool}` (see `app/adapters/envelope.py`). `data` carries the existing `events`, `heat`, `ticker` and `open` fields, unchanged.
2. **Require a token.** The endpoint requires a shared token in a header, compared in constant time. Missing or wrong token returns 401 with no body detail. Jarvis reads the token from its secret source, never a config file in Git.
3. **Reach it privately.** Expose it to Jarvis over Tailscale, or over HTTPS if both run on the EC2 host. Plain HTTP over the public internet is not acceptable for a token.
4. **Decide the public page's exposure.** Leave the public `/world` page and `/api/portal/world` as they are unless Dhruv decides otherwise. Record that decision in the crawler repo.
5. **Write the contract.** Add `docs/contracts/world-v1/` in this repo: field meanings, enums for `type` and `status`, the level scale, the heat formula, and an example payload.

**Acceptance:**
- Crawler tests cover 401 handling and the envelope shape.
- A contract test in Jarvis validates the example payload.

### BRN-004 — World feed adapter in Jarvis

Add `app/adapters/world.py` built on `AdapterClient`, like the trading and OCR adapters, with:

- Settings `WORLD_FEED_URL` and `WORLD_FEED_TOKEN`.
- Bounded timeouts and the per-adapter circuit breaker.
- `stale_after` of 2 hours.
- A schema check that rejects unknown `type` and `status` values.

With no URL configured, the adapter is a stub that reports "world feed not configured". It never returns invented events.

**Acceptance:** tests for:
- not configured;
- 401;
- timeout;
- an open circuit;
- a stale `data_as_of`;
- a malformed body;
- a good payload.

No test touches the network.

### BRN-005 — `news.world` tool and chat rung

Add a tool `news.world` with capability READ, risk SAFE and policy READ. Record this as **D-043**. Like D-042, the endpoint is owner-configured and the model supplies only filters, never a URL.

**Parameters** (all optional):
- `country`: ISO code or name, mapped to a code.
- `type`.
- `min_level`.
- `since_hours`: default 48.
- `open_only`.

**Output:**
- Matching events, each with title, level, status, time, source and link.
- The country's heat value.
- The top heat countries.
- The feed's age.

Lead the output with `STALE` when the feed is older than the adapter threshold.

**Wiring:**
- Add the tool to the `assistant` and `trading_research` agent definitions.
- Add a ladder rung in `app/agent/prompts.py`: current events and world risk go to `news.world` first, with sources and the feed time cited. The model must not present its own training knowledge as today's news.
- Describe the risk honestly. Heat measures how much severe news there is about a country, not whether it is good or bad; that is the crawler's own definition.

**Acceptance:**
- A scripted-engine test drives `news.world` and checks the cited source and age.
- A test shows chat reporting "world feed not configured" rather than answering from weights.

### BRN-006 — World history and the daily briefing

1. **Snapshot the feed.** Store an hourly snapshot in a `world_snapshots` table: `generated_at`, event IDs with level and status, and heat. Use the existing schedule module. Keep 30 days. Must pass on both SQLite and Postgres.
2. **Answer "what changed".** Add a tool `news.changes(since_hours)` listing new open events, escalations (level increased), resolutions, and heat movers. The diff is computed in Python, not by the model.
3. **Add a world section to the briefing.** `app/alerts/briefing.py` gets a `world` section filled in Python, consistent with the briefing's no-model rule: top 5 open events by level, heat movers, and the feed time. If the feed is unavailable, the section says so and the rest of the briefing still runs.

**Acceptance:**
- Diff tests cover new, escalated, resolved and unchanged events.
- A briefing test covers an unavailable feed.
- A retention test checks the 30-day limit.

### BRN-007 — Feed quality (crawler repo)

Measure before and after on a 7-day window. Commit the measurement script.

1. **More sources.** Add official RSS feeds, checking each outlet's terms for automated reading:
   - Global: Al Jazeera, DW, The Guardian World, NPR World, UN News.
   - India: The Hindu, Indian Express, PIB press releases.
   - Asia: Nikkei Asia headlines, if its RSS terms allow.
   - Central banks: Fed and RBI alongside the ECB.

   Store the outlet per document so diversity is measurable.
2. **Explain GDELT's absence.** Find out why GDELT events are missing, whether disabled, failing or filtered. Either fix it or document why it stays off.
3. **Better types.** Replace the dominant `other` with a small taxonomy: `conflict, geopolitical, election, economy, central_bank, markets, energy, tech, disaster, health, india`. Any model classifier must return a type from this enum or `other`, with the original kept for audit.
4. **Country tagging.** Raise country tagging to at least 70% of events. Use gazetteer matching first; use a model only for leftovers.

**Targets:**
- No outlet above 40% of events.
- `other` below 25%.
- Country coverage at least 70%.

Report the actual numbers even if targets are missed.

### BRN-008 — Free providers with privacy classes

Dhruv has Groq and Gemini keys plus free access to OpenRouter and Hugging Face Spaces. Jarvis already supports extra OpenAI-compatible providers through Settings (`OpenAICompatibleEngine`), so this ticket is about routing and privacy, not a new engine.

1. **Privacy class.** Add a `privacy` field to each provider: `private-ok` or `public-only`, defaulting to `public-only` for anything added through Settings. Groq and Gemini are set by Dhruv after he checks their data terms.
2. **Private turns.** A turn is private when it used private memory, a private pack or document fields. Jarvis must not send it to a `public-only` provider. If no `private-ok` provider is available, the reply says so and nothing is sent.
3. **Roles.** Each provider gets a role: `fast`, `deep` or `fallback`. The router builds its chains from roles instead of the fixed Groq → Gemini order. Defaults reproduce today's behaviour.
4. **Rate limits.** Free tiers rate-limit. A 429 puts that provider on cooldown (`app/agent/llm_budget.py` already does this for some) and the chain moves on. The reply's provider label is always the one that actually answered.
5. **Hugging Face Spaces.** A Space is added only if it serves `/v1/chat/completions`. Classification and embedding Spaces are tools, not chat providers, and wait for a concrete use.

**Acceptance:**
- A private turn with only `public-only` providers configured is refused with a clear message (test).
- A 429 on the first provider falls through to the next, and the label shows the second (test).
- An OpenRouter free model answers a chat turn on staging.

## Part B — Skill audit and fixes

### How each skill was tested (1 Dec 2026)

1. **In-process tools.** Every in-process tool was called through the real `execute_tool` path (permission check, approval hash, handler) on a throwaway SQLite database. Network calls went to real hosts.
2. **Node tools.** A local Jarvis server ran on a throwaway database. The real `nodes/pc/agent.py` enrolled as a node with one allowed root, and every node tool was called through `POST /api/v1/nodes/dispatch`.
3. **Missions and endpoints.** One mission ran on the echo engine. Every route group was listed from `/openapi.json`.
4. **Trading engine.** The live crypto engine at `52.62.37.4:8080` was probed for the trading-v1 routes.

**Not tested:** anything that needs a model key (none on the dev machine). Planner quality and agent reasoning are verified by BRN-001's live smoke table and SKL-012.

| Skill | Result | Verdict |
|---|---|---|
| `memory.write / read / search` | Wrote, found by paraphrase, read back | Works. Chat cannot save a fact, because no chat tool writes memory |
| `memory.forget` | Refused without approval; deleted with one | Works as designed |
| `devices.status`, `knowledge.lookup`, `tasks.suggest` | Correct output | Work |
| `web.fetch` | Fetched a page after approval | Works, but no private-address guard: a request to the cloud metadata address (169.254.169.254) was attempted and failed only because the test machine is not on EC2. **Jarvis runs on EC2** |
| `web.search` | "not configured (no SEARCH_API_KEY)" | Honest; fixed by Sprint 09 |
| `extract_document` (OCR) | `OCR_BASE_URL` unset → stub. Takes only a path on the Jarvis host | Unusable from phone or chat |
| `trading.crypto.*`, `trading.nse.*` | Live engine returns **404 for every trading-v1 route** (`/integration/v1/signals`, `/positions`, `/market/overview`, …). Its `/integration/v1/health` responds, but not in the envelope format | **All 4 trading tools and 5 trading agents cannot work against the real engine** |
| Trading tools' policy | All are `external`, so every read parks for approval | A portfolio analyst run can raise up to 8 approval cards for read-only data |
| `system.stats` | Correct | Works |
| `fs.list / read / write / delete` | Root jail held: `../` and `/etc/hosts` refused | Jail works. **Relative paths resolve against the agent's working directory, not the root**, so `fs.read note.txt` fails for a file inside the root. `fs.write` overwrites without approval |
| `shell.exec` | `rm -rf /tmp/x` ran; `ls; cat /etc/passwd` ran both commands; `git status` escaped the root | **Critical.** With no `--allow` list, anything runs (`nodes/pc/agent.py` lines 342–343). With a list, only the first word is checked and the command goes through `shell=True`, so chaining bypasses it. Shell commands are not confined to the roots |
| `http.check` | Registered, used by no agent | Dead weight or a missing grant |
| Missions on the echo engine | "Check disk space on my machines" ran as one `assistant` task. It returned the echo greeting and was marked **COMPLETED** | A mission that did nothing reports success |
| Reminders and watchers | No API routes and no tools. Reminders are todo due dates sent over Telegram; watchers come only from environment variables | Not usable from chat or the app |
| Todos vs work tasks | Two task systems: 21 seeded todos (`/api/v1/todos`) and work tasks (`/api/v1/tasks`). Chat can only suggest work tasks | Confusing; chat cannot see the focus list |
| Agency module | 44 routes, no agent or tool can reach it | Frozen per the brain plan; needs a decision |
| `/ready`, `/api/v1/adapters/health` | Lists Groq, Gemini, search and Telegram; adapters `count: 0, overall: unknown` | Trading, OCR and the world feed are invisible to health checks |

### Tickets, in priority order

#### SKL-001 — Make `shell.exec` and `fs.*` safe on nodes (critical)

**Shell:**

1. **Default deny.** A node with EXECUTE must start with an explicit `--allow` list. "Allow anything" requires `--allow-any-shell`, and only on a node marked `untrusted_ok`.
2. **No shell.** Parse with `shlex.split` and run argv directly (`shell=False`). Refuse shell metacharacters (`; | & $ \` > < ( )` and newlines) outright, with a clear error.
3. **Stay in the root.** Run in the first root, with `HOME` set to it. Refuse arguments that are absolute paths or `..` paths outside the roots, for commands in a small path-taking set (`cat, ls, rm, cp, mv, git -C`).

**Files:**

4. **Fix relative paths.** Resolve them against the first root, not the process's working directory.
5. **Gate overwrites.** `fs.write` on an existing file parks for approval: it becomes DANGEROUS when the target exists. Creating a new file stays INTERNAL_WRITE. Record as a decision.
6. **Direct dispatch (owner decision, 1 Dec 2026).** Keep `POST /api/v1/nodes/dispatch` without approval cards, since Dhruv is the caller, but only once items 1–5 have landed. Log every call: tool, arguments, node, result and time. `fs.delete`, and `fs.write` onto an existing file, need an explicit confirm flag in the request; the PWA shows a confirm dialog.
7. **Keep credentials out of the repo.** `node.json` is stored in the user's config directory (`~/.config/jarvis-node/`), not beside the script. It is gitignored today, but it is still secret material inside a repository checkout.

**Acceptance:**
- Node tests prove each bypass from the audit is refused: `ls; cat /etc/passwd`, `rm -rf`, `$(…)`, an absolute path outside the roots, and starting without `--allow`.
- A relative `fs.read` inside the root works.
- Overwriting a file needs approval.

#### SKL-002 — Fetch SSRF guard, pulled forward from Sprint 09 WEB-001

Jarvis runs on EC2, where 169.254.169.254 serves instance credentials. Do Sprint 09's WEB-001 here instead: block private, loopback, link-local and metadata addresses on every redirect hop, and pin the resolved IP. Also, as an operations step, require IMDSv2 with a hop limit of 1 on the instance, so a request without a token gets nothing.

**Acceptance:** WEB-001's tests, plus a recorded check that the instance enforces IMDSv2.

#### SKL-003 — Make the trading tools real

1. **Implement the routes in the engine.** In `crypto-signal-engine`, implement the trading-v1 routes Jarvis already expects (`app/contracts/trading_v1/routes.py`):
   - `/integration/v1/health`, `/market/overview`, `/signals`, `/positions`, `/trades`, `/performance`, `/risk`, `/strategies`;
   - GET only, in the envelope format, with the `CRYPTO_INTEGRATION_API_TOKEN` bearer token;
   - validated by the contract tests in `docs/contracts/trading-v1`.

   Do the same for the NSE engine (`~/personal/nse`) after confirming where it is deployed.
2. **Stop the approval storm.** Reclassify trading reads from `external` to `read` as **D-044**, with the same reasoning as D-043: the endpoint is owner-configured, GET only, and the model chooses only an enum resource, never a URL. The analysts stay unable to place orders (D-037).
3. **Smoke test live.** Each resource returns `ok` with a fresh `data_as_of`, or a precise `unavailable` reason.

**Acceptance:**
- Contract tests pass in both engines.
- A live smoke run, with the date recorded, shows every resource answering.
- A portfolio-analyst mission completes without approval cards.

#### SKL-004 — Chat can remember, with review

Add a chat-only tool `memory.propose(key, value, reason)` that files a memory **candidate**, not a fact. Candidates appear in the Memory panel for accept, edit or reject (brain plan B2). Chat replies "I've noted that for you to confirm", never "I'll remember". Show dates in IST in memory tool output: an entry learned at 04:30 IST currently reads as the previous day.

**Acceptance:**
- "Remember I use Zerodha" creates a candidate.
- Accepting it makes `memory.search` find it in a new session.
- Rejecting it leaves no trace in search.

#### SKL-005 — Todos and reminders reachable from chat

1. **Read the focus list.** Add `todos.next` and `todos.list(track?)` with policy READ for chat, so "what should I work on?" uses the focus list.
2. **Create with reminders.** Add `todos.add(title, due_at?, track?)` with INTERNAL_WRITE. A due time schedules the existing Telegram reminder, and the reply states the time in IST.
3. **One task system.** Owner decision: merge work tasks into todos, or keep both with a written boundary. Until then, chat names which list it used.

**Acceptance:** scripted-engine tests for "what's next", "remind me to call the CA at 6 pm tomorrow" (todo with due time and a reminder queued), and IST rendering.

#### SKL-006 — Watchers become usable; `http.check` gets an owner

1. **API.** Add `GET/POST/PATCH /api/v1/watchers` (list, create, pause) next to the environment seeding. Environment-seeded watchers stay read-only.
2. **Chat.** Add a `watchers.status` tool with policy READ: "is my site up?" answers from the latest check, not a fresh request.
3. **`http.check`.** Grant it to `operator` for on-demand checks, or delete it. No tool should be registered without a user.

**Acceptance:** API tests for create, pause and list; a chat test reads a watcher's last result.

#### SKL-007 — Missions cannot claim success they did not earn

1. **Echo engine.** When the planner or an agent ran on the echo engine, the mission ends `FAILED` with "no model configured". It is never `COMPLETED`.
2. **Planner fallback.** A single-task fallback plan (planner output unparseable) is marked on the mission and in its summary.
3. **Required tools never called.** A task whose objective mentions a capability, but whose agent called no tool, is flagged in the summary as "answered without using tools". It is a flag, not a failure, so the user can judge.

**Acceptance:** the audit's "check disk space" mission on echo ends `FAILED` with that reason; tests cover the fallback flag.

#### SKL-008 — Approval batches for research

A research task can raise many approval cards, one per search or fetch. Let an agent request **one approval for an exact list of calls**: for example, five search queries listed verbatim. Each call still hashes and is consumed once, so approval is still bound to exact actions (D-034), but the user decides once per batch. Record as a decision before shipping. Telegram inline approval shows the whole list.

**Acceptance:**
- A batch approval runs exactly the listed calls.
- A changed argument is refused.
- Each call is single-use.
- Expiry applies to the batch.

#### SKL-009 — Every integration visible in health

`/ready` and `/api/v1/adapters/health` list crypto engine, NSE engine, OCR, world feed and search with `unconfigured | healthy | degraded | down` and the last error. The Settings panel shows the same list. No integration is silently absent.

**Acceptance:** tests for each state; the audit's `count: 0, overall: unknown` becomes a full list of `unconfigured` entries.

#### SKL-010 — OCR: decided, moved to Sprint 17

Dhruv chose to integrate DocAI (`~/personal/ocr`) with Jarvis as a two-way dataset loop (master plan, Sprint 17). In this sprint, only make the current state honest:
- `extract_document` reports "OCR not configured" in health (SKL-009);
- the `research` agent keeps the tool but says plainly when it is unavailable.

No adapter changes here; the adapter is realigned to DocAI's API in Sprint 17.

#### SKL-011 — Agency module: decided, tools in Sprint 15

Keep the module. Read-only `agency.*` tools come in Sprint 15. No work in this sprint.

#### SKL-012 — Skill smoke suite

Turn this audit into `scripts/skill_smoke.py`:

- **Offline mode (CI):** every registered tool through `execute_tool` on a temporary database, including approval refusal and acceptance. It fails if any registered tool is unused by every agent and has no exemption entry.
- **Live mode (staging):** a real node, real engines and real providers. Prints a pass/fail table like the one above.

The live run is part of every deploy checklist.

**Acceptance:** CI runs the offline mode. A live run is attached to the sprint close-out.

## Out of scope

- Moving the crawler into Jarvis, or merging repositories (D-028).
- Trading or position changes based on world risk. Analysts stay read-only (D-037).
- Web search and browser control (Sprint 09).
- Push notifications for world events. The alert inbox may come later with its own rules (D-039).

## Acceptance for the sprint

- Asking "what's the risk in the Middle East today?" returns crawler events with links and the feed's age, or says plainly that the feed is unavailable.
- An escalated answer is visibly labelled, uses the configured stronger model, and respects its own cap.
- The world feed is token-protected and versioned. Jarvis does not depend on the public endpoint.
- The briefing's world section is computed in Python and survives a feed outage.
- Feed-quality numbers are reported before and after.
- Every bypass in the audit table is refused by a test: shell chaining, shell with no allowlist, metadata-address fetch.
- The trading tools return live data from the real engines, or a precise reason.
- Chat can propose a memory, list and add todos with reminders, and read watcher status.
- No mission reports `COMPLETED` when it ran on the echo engine.
- `scripts/skill_smoke.py` runs offline in CI, and a live run is attached to the close-out.

## Implementation kickoff

> Implement `docs/sprints/CURSOR-SPRINT-08-STRONG-BRAIN-AND-WORLD-NEWS.md`. Start with BRN-001: report branch and dirty state, then land the D-041/D-042 work without resetting or bulk-cleaning the tree, and run the smoke table on staging. Next do SKL-001 (node shell and file safety) and SKL-002 (fetch SSRF guard) before anything else widens agent capability; reproduce each bypass from the Part B audit table as a failing test first. SKL-010 and SKL-011 are decided (see the master plan); do only what their tickets say. BRN-008 lands before any OpenRouter or Hugging Face provider is enabled. Trading-v1 routes (SKL-003) are implemented in the engines' own repositories against the existing contract, not by loosening Jarvis's adapter. BRN-003 and BRN-007 are in `~/personal/Tennis-bet/crypto-signal-engine`; keep the crawler there and change it only through its own tests and commits. Do not point Jarvis at the public unauthenticated endpoint. Do not invent events, model IDs or prices; every missing input is reported. Record D-043 before `news.world` ships. Run the suite on SQLite and Postgres for every storage change. Do not deploy to the production `jarvis` service; deployment is a separate owner action.
