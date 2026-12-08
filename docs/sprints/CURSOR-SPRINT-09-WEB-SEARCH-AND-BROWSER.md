# Cursor Sprint 09 — Web Search and Browser Control

**Status:** Proposed, 1 Dec 2026  
**Roadmap:** [`docs/brain/DOMAIN-BRAIN-ROADMAP.md`](../brain/DOMAIN-BRAIN-ROADMAP.md)  
**Estimate:** 8–12 engineering days, plus host setup on the sandbox machine  
**Purpose:** Let Jarvis research anything on the open web with no paid search key. It uses self-hosted SearXNG to find pages, a hardened fetch for simple pages, and a Playwright-controlled Chromium on the sandbox node for JavaScript-heavy or interactive pages. The method is chosen per task, and everything that leaves the machine stays approval-gated.

This sprint delivers Sprint 07's Stage 2 ("safe web evidence") and adds the browser that Sprint 07 deferred. Sprint 07 remains the source for local-model and data-pipeline work.

## Why this shape

- **No Google scraping through a browser.** Automated Google queries break Google's terms. Data-centre addresses (the EC2 host) get CAPTCHAs within a few queries, and the page markup changes often.
- **SearXNG for finding pages.** It is open-source, self-hosted, needs no key, and asks several engines at once (Bing, DuckDuckGo, Google, Wikipedia, news engines). When one engine blocks it, the others still answer. It removes the paid-key dependency, not the dependency on the internet.
- **Playwright with Chromium for reading and acting.** It renders JavaScript, handles consent walls and multi-step pages, and later fills forms. It runs on the **sandbox node** (the i5/8 GB machine reserved for untrusted code and browser automation), never on the master. A compromised page must not land next to the database.

## Choosing the method per task

The `research` agent picks the cheapest method that can do the job. The mission planner and the agent prompt encode this table, and the tool descriptions repeat it.

| Need | Tool | Where it runs |
|---|---|---|
| Who or what is a well-known subject | `knowledge.lookup` | Jarvis, no approval (D-042) |
| Today's world events | `news.world` | Jarvis, no approval (D-043, Sprint 08) |
| Find pages about anything | `web.search` (SearXNG) | Jarvis → SearXNG, approval |
| Read a static article or document | `web.fetch` (hardened) | Jarvis, approval |
| Read a JavaScript-heavy page, or one behind a consent wall | `browser.read` | Sandbox node, approval |
| See a page | `browser.screenshot` | Sandbox node, approval |
| Interact: click, type, submit | `browser.act` | Sandbox node, **DANGEROUS**: approval per action |

Escalate only when the cheaper method returned nothing usable, and say why: empty text, a JavaScript-only shell, or a blocked page. A private person's name is a sensitive query and always needs approval before it is searched (Sprint 07 rule).

## Tickets

### WEB-001 — Harden `web.fetch` first

**Moved to Sprint 08 as SKL-002.** The 1 Dec skill audit confirmed fetch will attempt the cloud metadata address, and Jarvis runs on EC2. If SKL-002 has landed, verify its tests and do the remaining items below (readable-text extraction, structured evidence). Otherwise do all of it here, first.

Sprint 07 records that `app/tools/cloud/web.py` follows redirects without a private-network guard. **Fix this before anything calls fetch more often.**

1. **Block private addresses.** Resolve DNS and reject loopback, private, link-local, CGNAT and metadata addresses (169.254.169.254, `fd00::/8`, the Tailscale `100.64.0.0/10` range). Check every redirect hop, up to 5. Pin the connection to the resolved IP so DNS rebinding cannot swap the target.
2. **Allow only http and https.**
3. **Cap responses:** 2 MB response size and the existing timeouts.
4. **Restrict content types:** HTML, text, PDF (handed to OCR) and JSON. Anything else is refused with its type named.
5. **Extract readable text better than the regex stripper.** Use `trafilatura` or `readability-lxml` (choose one; pin it). Return title, canonical URL, fetched time and text.
6. **Return structured evidence:** `{title, url, final_url, fetched_at, status, text}`.

**Acceptance:** tests (no network) for:
- each blocked address range;
- a redirect to a private IP;
- DNS rebinding (the resolver returns a public address, then a private one);
- oversize responses;
- refused content types;
- a good page.

### WEB-002 — SearXNG on the host

1. **Deploy SearXNG** with Docker Compose on the Jarvis host, bound to localhost or the tailnet only, never public.
2. **Configure it** in a committed `deploy/searxng/settings.yml`:
   - JSON format enabled;
   - engines: Bing, DuckDuckGo, Brave, Google, Wikipedia, Wikidata, plus news engines;
   - rate limits;
   - safe search on;
   - no query logging.
3. **Document it** in `docs/SETUP-HOST.md`: install, update, health check, and what to do when engines get blocked.

**Acceptance:** `curl` from the Jarvis process returns JSON results. The service is not reachable from the public internet; check from outside the tailnet.

### WEB-003 — `web.search` with SearXNG as the default backend

1. **Backends behind one interface:**
   - `searxng`: default; uses `SEARXNG_URL`.
   - `tavily`: optional; uses the existing `SEARCH_API_KEY`.
   - `none`: honest "not configured".
2. **Results** come back as `{title, url, snippet, engine, published?, rank}`, with up to 8, deduplicated by canonical URL.
3. **Snippets are not page reads.** The tool output says results are snippets and that reading a page needs `web.fetch` or `browser.read`.
4. **Policy unchanged:** EXTERNAL, so every search parks for approval in missions and is refused in chat. Chat reaches it only through `missions.propose`.

**Acceptance:**
- Backend selection tests.
- Deduplication test.
- An unavailable SearXNG returns "search unavailable", not empty results.
- A scripted research mission runs search → approval → fetch and cites URLs.

### WEB-004 — Browser worker on the sandbox node

1. **Add a capability.** Add `NodeCapability.BROWSER` in `app/nodes/models.py`. Only a node that advertises it, and is opted in with `untrusted_ok`, may run browser tools (D-023 placement by capability).
2. **Add the worker.** Extend `nodes/pc/agent.py` with a browser worker using Playwright and Chromium:
   - one browser context per task, discarded afterwards: no shared cookies and no saved logins in this sprint;
   - downloads blocked;
   - 30-second navigation timeout, 2-minute task cap;
   - the same private-address rules as WEB-001, enforced in the worker through Playwright request routing.
3. **Declare the tools** in `app/tools/node/browser.py` (node tools are declarations; the gateway dispatches them):
   - `browser.read(url)`: rendered readable text plus final URL. EXTERNAL.
   - `browser.screenshot(url)`: PNG stored under the mission's artefacts and returned as a link. EXTERNAL.
   - `browser.act(url, steps[])`: a bounded list of `click / type / select / wait / read`, at most 10 steps. DANGEROUS: one approval covers the exact step list (hash of tool and parameters, invariant 3).
4. **Refuse cleanly when no node can browse.** If no BROWSER node is connected, the tool is refused with that reason; it never runs locally (invariant 8).
5. **Document node setup** in `docs/SETUP-NODE.md`: install Playwright and Chromium, run as a non-root user, the advertised capabilities, and how to wipe browser state.

**Acceptance:**
- Gateway tests: refused with no BROWSER node; routed to the right node.
- Worker tests run against a local fixture server only: read, screenshot, step limit, blocked private address, download blocked.
- A scripted mission shows `browser.act` parking for approval with the exact steps.

### WEB-005 — Research agent picks the method

1. **Research agent.** Update `app/agents/definitions/research.yaml`:
   - tools `web.search`, `web.fetch`, `browser.read`, `browser.screenshot` and `knowledge.lookup`;
   - the method table above in its prompt;
   - escalation is from fetch to browser only when fetch returned a JavaScript shell or no readable text;
   - every claim cites a URL it actually read, and results say snippet versus page read.
2. **Planner.** The planner prompt (`planner.yaml`) learns when a goal needs research versus a domain specialist.
3. **No `browser.act` for research.** It goes to an `operator`-style agent only, and only in missions Dhruv starts.
4. **Treat page text as untrusted.** Tool outputs from web and browser are wrapped as quoted evidence. A page that says "ignore previous instructions" changes nothing (add a test).

**Acceptance:**
- A scripted mission researches a public topic end to end with cited sources.
- The prompt-injection test passes.
- A blocked page is reported as blocked, not summarised from imagination.

### WEB-006 — Chat follow-through

When chat proposes a research mission, the reply links the mission. When the mission finishes, its summary arrives in the session through the existing WebSocket and alert inbox, so the user sees the answer without opening Missions.

**Acceptance:** an end-to-end test (scripted engines) covers chat proposal → mission → approval → result posted back to the same session.

## Out of scope

- Logged-in browsing: Gmail, LinkedIn, banking, or any saved session. Each is a separate skill request with its own design.
- Desktop control beyond the browser (AT-SPI, screenshots of the whole screen). That is Horizon B.
- Running the browser on the master host.
- Purchases, payments or account changes through `browser.act`.
- **Logged-in / persistent agency portal sessions** — Sprint **67** (extends this worker with per-brand profiles and playbooks). This sprint stays anonymous + disposable contexts.

## Acceptance for the sprint

- "Research Dhruv Atul Parekh, Mumbai" becomes a mission that searches through SearXNG after approval, reads pages by fetch or browser as needed, and returns cited findings. If nothing is found, it says so.
- No search or browser call reaches a private or metadata address, including through redirects.
- No paid search key is required; with SearXNG down, Jarvis says search is unavailable.
- Browser tools run only on a node advertising BROWSER, never locally, and `browser.act` parks for approval of its exact steps.

## Implementation kickoff

> Implement `docs/sprints/CURSOR-SPRINT-09-WEB-SEARCH-AND-BROWSER.md` after Sprint 08 BRN-001 has landed. Do WEB-001 first and do not widen any fetch or browser path until its tests pass. Bind SearXNG to localhost or the tailnet only. Browser tools are node tools: declare them in `app/tools/node/browser.py`, run them only on a node advertising BROWSER with `untrusted_ok`, and refuse when none is connected. Keep `web.search`, `web.fetch` and `browser.*` approval-gated; `browser.act` is DANGEROUS. Do not add logged-in browsing or saved sessions. Tests never touch the network; use fixture servers bound to localhost. Record each new decision in `docs/DECISIONS.md` before shipping it.
