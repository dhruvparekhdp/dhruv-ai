# Cursor Sprint 07 — Local-first thinking and reliable data

**Status:** Scope updated 1 Dec 2026. Work is on `cursor/local-first-thinking` and is not on the pull requests in review. Not deployed. No model was downloaded.

## Stage 0 against this worktree

The sprint audit describes the dirty parent checkout on `review/all-open-prs`. That tree was not switched or edited. The nested `dhruv-ai/` clone was not edited.

This worktree is `cursor/local-first-thinking`, cut from `cursor/continuity-daily-use` at `4ee7dd0`. Chat history, reviewed memory, and the daily briefing are already on that stack. `run_turn` calls `engines.chat` through `asyncio.to_thread`. It does not call `complete()` directly.

| Check | State |
|---|---|
| Brain continuity | Present on the parent commits of this branch. Not reimplemented. |
| `web.fetch` private addresses | Refused, including after a redirect. Covered by fake-transport tests. |
| Keyless search | Unavailable unless `SEARXNG_URL` is set. The query is not sent. |
| Paid search | Tavily remains optional and is not required. |
| Page scraping | Not the basic path. |
| Ollama / Lenovo | Not rechecked. No package was installed and no weights were pulled. |
| Claude export | Parser and review only. No real archive is in git. |
| EC2 | Not contacted. |
| Postgres | Not run. |

## What this branch contains

- Public page fetch with timeout, size cap, content-type check, and redirect checks.
- SearXNG search when configured. Snippets are labeled unfetched.
- Secret-shaped queries are refused before any request. Both web tools still require approval.
- Arithmetic and one exact stored user fact can be answered without a model.
- Claude export preview, accept, and delete.
- Held-out English, Hindi, and mixed checks that are separate from the training export.

## Still open

- A live SearXNG broker. Until `SEARXNG_URL` is set, search reports unavailable.
- Lenovo hardware, disk, Tailscale, and Ollama are unverified, so no model choice is made.
- No adapter, continued pretraining, or from-scratch training.
