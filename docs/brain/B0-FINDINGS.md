# B0 findings verified on this branch

The sprint cited a Claude review that is not in the repository. These are the
claims in `docs/sprints/CURSOR-SPRINT-04-BRAIN-CORE.md`, checked against the
code on `cursor/brain-scope-isolation`. Unrelated security findings stay out
of this sprint.

| Claim | Status | Evidence |
|---|---|---|
| `memory.search` with an omitted scope reads every mission | Confirmed, fixed | `app/memory/store.py` `candidates()` now limits an omitted scope to user and project. A mission id adds only that mission. Tests in `tests/test_memory.py`. |
| The orchestrator sends only the current prompt | Confirmed, fixed | `run_turn` called `engines.complete` with the current prompt only. `telemetry.list_turns` is now the session source, and `app/brain/context.py` builds the prompt from it. |
| Prompts still describe Phase 1 as if chat had no tools | Confirmed, left in place | `BASE_SYSTEM_PROMPT` still says the chat path cannot run shell, code, or trading. That is still true. The character contract adds disagreement and uncertainty without granting those tools. |
| The engine call blocks the event loop | Confirmed, fixed | `Orchestrator.run_turn` awaits `asyncio.to_thread` for `EngineRouter.chat`. |
| Memory panel and ratings already exist | Confirmed | Extended with candidates and an optional feedback reason. The panel UI was not rewritten. |
| The working tree is dirty and contains a nested clone | Confirmed, preserved | This branch was cut from `origin/main`. The dirty checkout and `dhruv-ai/` were not reset or deleted. |
| Gemini's app is nearly done | Out of scope for UI | Response fields added to `/api/v1/command` are optional. Existing fields are unchanged. No iOS or Android screen was edited. |

Postgres coverage uses the same SQL as SQLite. Run
`JARVIS_TEST_DATABASE_URL=postgresql://... pytest -q tests/test_brain.py tests/test_memory.py`
when a server is available.
