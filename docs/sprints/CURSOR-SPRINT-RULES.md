# Rules for every Cursor sprint

Every sprint document in `docs/sprints/` follows these rules. A sprint's own text wins only where it says so explicitly.

## Before starting

1. **Read** `CLAUDE.md`, `docs/DECISIONS.md`, `docs/MASTER-PLAN.md` (order and decisions) and the sprint document in full.
2. **Report the state:** current branch, HEAD and `git status`. Never `reset`, `clean`, `stash drop` or switch away from uncommitted work. Never edit the nested `dhruv-ai/` clone.
3. **Check the dependencies.** Confirm that the sprints listed under "Depends on" are merged into `main`. If one is not, stop and say which.

## Branch and commits

- **Branch:** `sprint/<NN>-<short-name>` from `main`.
- **Commits:** one per ticket, message `<TICKET-ID>: <summary>`. No `Co-Authored-By` or session lines.
- **Other repositories** (crypto engine, NSE, DocAI) get their own `sprint/<NN>-jarvis` branch and their own tests.

## Engineering

- **Failing test first.** Every fix or feature starts with a failing test.
- **No network, no tokens.** Tests use scripted engines (`tests/conftest.py`) and fixture servers bound to localhost.
- **Both databases.** Every storage change passes on SQLite and on Postgres 16:

  ```bash
  JARVIS_TEST_DATABASE_URL=postgresql://jarvis:jarvis@localhost:5432/jarvis_test .venv/bin/python -m pytest -q
  ```
- **Keep `make check` green.** Add baseline debt only when it matches an already-accepted pattern (for example, the tool-handler `arg-type` entries), and say so in the commit.
- **Decisions first.** Record new decisions in `docs/DECISIONS.md` before the code that depends on them.
- **Invariants.** The invariants in `CLAUDE.md` are not negotiable.
- **Honesty.** No fabricated data, model IDs, prices or metrics. Missing input is reported. The UI shows only real backend data.
- **Comments** explain why, and match the surrounding style.

## Owner steps

Tickets or steps marked **[OWNER]** need Dhruv: keys, AWS, GitHub settings, devices, documents, consent, decisions. Do everything around them and list exactly what is needed in the report. Never fake an owner step, for example by mocking a live check and calling it done.

## Finishing a sprint

1. Run the full gate: `make check` and the Postgres run. Run `python scripts/skill_smoke.py --offline` once it exists (Sprint 08 SKL-012), and `pytest tests/ui -q` once it exists (Sprint 22).
2. Update `docs/brain/SKILLS-CATALOG.md` ("Today" column, with evidence) and the milestone table in `docs/MASTER-PLAN.md`.
3. Write `docs/sprints/reports/SPRINT-<NN>-REPORT.md`:
   - tickets done or blocked, with commits;
   - tests added and the counts on both databases;
   - decisions added;
   - owner steps outstanding;
   - risks;
   - deploy notes: environment variables, data migrations, rollback.
4. Open a PR to `main` with the report as the description. **Do not merge and do not deploy.** Dhruv reviews, merges, and releases with a `v*` tag (`docs/CI-CD-EC2.md`).
