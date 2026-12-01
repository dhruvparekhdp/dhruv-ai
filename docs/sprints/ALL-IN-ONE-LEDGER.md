# All-in-one ledger

Branch `build/all-in-one`, started from `review/all-open-prs` at `af26bef`.
Statuses: `todo · in-progress · done · blocked-owner · blocked-external · deferred`.

Postgres was not run. `JARVIS_TEST_DATABASE_URL` is unset, and this machine has no `psql` or Docker. No `stage/S<n>-done` tag is set.

## S0

| ID | Status | Commit | Tests | Gate | Notes |
|---|---|---|---|---|---|
| S0-01 | done | `38a6e0e` `34b0cbf` `17e6cd0` `3c80ce3` `8149352` | conversation, knowledge, chat ladder | SQLite below | Existing work grouped. `data/`, `tmp/`, `output/`, the zip, `:-`, and the nested `dhruv-ai/` clone stayed out. |
| S0-02 | done | this file | — | — | Ledger created. |
| S0-03 | done | — | `pytest -q`: 457 passed, 1 failed | ruff and mypy baselines matched | The failure was `JARVIS_LOCAL_RESET` missing from `.env.example`. Postgres not run. |
| S0-04 | done | `c9f52f1` | `tests/test_dev_setup.py` passed after the example line | — | The only baseline red was the new blank variable. |
| S0-05 | blocked-owner | — | — | — | Live smoke still needs a host with real keys. Checklist below. |

### S0-05 checklist for Dhruv

Run on the current host, then paste the results back into this row:

- Chat answers a device question from a real check-in, or says the check-in is missing.
- `knowledge.lookup` answers a public person without an approval card.
- A secret-shaped query is not sent to search.
- `/local/passcode` stays closed when a passcode is already set and when a proxy adds `X-Forwarded-For`.
- One reminder and one mission still complete after a process restart.

## S1

| ID | Status | Commit | Tests | Gate | Notes |
|---|---|---|---|---|---|
| S1-01 | todo | — | — | — | Node shell default-deny. |
| S1-02 | todo | — | — | — | Relative paths and overwrite approval. |
| S1-03 | todo | — | — | — | Direct dispatch audit after S1-01 and S1-02. |
| S1-04 | todo | — | — | — | Move `node.json` to `~/.config/jarvis-node/`. |
| S1-05 | done | sprint 20 | `tests/security/test_hardening.py` | SQLite | Shared `app/core/netguard.py`. Postgres not run. |
| S1-06 | done | `c9f52f1` | `tests/test_local_passcode.py` | SQLite pass | Forwarded headers, non-loopback peers, and an existing passcode close the page. |
| S1-07 | done | sprint 20 | — | — | No JWT signing code exists. Recorded in the closure note. |
| S1-08 | done | sprint 20 | `tests/security/test_hardening.py` | SQLite | Omitted search is user and project only. |
| S1-09 | done | sprint 20 | `tests/security/test_hardening.py` | — | httpx logs at WARNING and bot tokens are redacted. |
| S1-10 | done | sprint 20 | `tests/security/test_hardening.py` | — | `extract_document` stays inside `JARVIS_UPLOAD_DIR`. |
| S1-11 | done | sprint 20 | `tests/security/test_hardening.py` | SQLite | Missing key with stored rows is `unreadable`, not a new key. |
| S1-12 | blocked-owner | — | — | — | IMDSv2 on the EC2 instance. Cursor does not change AWS settings. |
| S1-13 | todo | — | — | — | Live node bypass replay. |

## S2–S6

| ID | Status | Notes |
|---|---|---|
| S2-01 | todo | Missions cannot fake success. |
| S2-02 | todo | Every integration in health. |
| S2-03 | todo | Remove stale refusals. |
| S2-04 | todo | Mood path off the event loop. |
| S2-05 | todo | Skill smoke suite. |
| S2-06 | done | Follow-up depth and watcher interval are enforced. Postgres not run. |
| S3-01 | todo | CI on both databases. |
| S3-02 | todo | Deploy workflow and script. |
| S3-03 | todo | Deploy script tests. |
| S3-04 | blocked-owner | AWS and GitHub setup. Cursor does not change those settings. |
| S3-05 | todo | Postgres connection pool. |
| S3-06 | todo | Mission resume after restart. |
| S3-07 | todo | Monitoring basics. |
| S3-08 | todo | Split `app/main.py`. |
| S3-09 | blocked-owner | Turn the live scheduler on. |
| S3-10 | blocked-owner | Backup and restore drill. |
| S4-01 | todo | Stronger escalation. |
| S4-02 | todo | Provider privacy classes. |
| S4-03 | todo | Memory proposal queue. |
| S4-04 | todo | Todos and reminders. |
| S4-05 | todo | Watchers API. |
| S4-06 | todo | Approval batches. |
| S4-07 | blocked-owner | Gemini deep model name and provider terms. |
| S5-01 | todo | Trading integration reads. |
| S5-02 | blocked-owner | NSE deployment location. |
| S5-03 | todo | Read-only trading in chat. |
| S5-04 | todo | World feed contract. |
| S5-05 | todo | World adapter. |
| S5-06 | todo | World snapshots. |
| S5-07 | todo | Feed quality. |
| S5-08 | blocked-owner | Staging tokens and a live feed check. |
| S6-01 | todo | Persona file. |
| S6-02 | todo | Context assembler. |
| S6-03 | todo | Evidence record. |
| S6-04 | todo | Verify step. |
| S6-05 | todo | `python.run` on the sandbox node. |
| S6-06 | todo | IST in replies and the UI. |
| S6-07 | todo | Evaluation harness. |

## S7–S18

| ID | Status | Notes |
|---|---|---|
| WEB-002 | todo | Sprint 09 search work. SearXNG on EC2 is owner work. |
| WEB-003 | todo | Sprint 09. |
| WEB-004 | todo | Sprint 09. |
| WEB-005 | todo | Sprint 09. |
| WEB-006 | todo | Sprint 09. Playwright on the sandbox is owner work. |
| KNW-001 | todo | Pack tables stay on the EC2 SQLite file. |
| KNW-002 | todo | Knowledge packs. |
| KNW-003 | todo | Knowledge packs. |
| KNW-004 | todo | Knowledge packs. |
| KNW-005 | todo | Knowledge packs. |
| KNW-006 | todo | Knowledge packs. The repository list is owner work. |
| S9-01 | todo | Episodes. |
| S9-02 | todo | Episode search. |
| S9-03 | todo | Morning brief. |
| S9-04 | todo | One thread across clients. |
| S9-05 | todo | Correction reasons. |
| UI-01 | todo | Design tokens. |
| UI-02 | todo | App shell modules. |
| UI-03 | todo | Mode switch. |
| UI-04 | todo | Command layout. |
| UI-05 | todo | Ambient mode. |
| UI-06 | todo | Safe Markdown. |
| UI-07 | todo | Reply metadata. |
| UI-08 | todo | Mission timeline. |
| UI-09 | todo | Approvals. |
| UI-10 | todo | Agents and skills centre. |
| UI-11 | todo | Knowledge and memory. |
| UI-12 | todo | Fleet. |
| UI-13 | todo | World page. |
| UI-14 | todo | Profiles. |
| UI-15 | todo | Scorecard. |
| UI-16 | todo | Mobile parity. |
| UI-17 | todo | Polish. |
| UI-18 | todo | UI test harness. |
| S11-01 | todo | Workspace store. |
| S11-02 | todo | Repository inspect and test. |
| S11-03 | todo | Repository patch. |
| S11-04 | todo | Engineer agent. |
| S11-05 | todo | Workspace view. |
| S12-01 | todo | Read-only agency tools. |
| S12-02 | todo | Agency agent. |
| S12-03 | todo | Content drafts. |
| S12-04 | todo | E-commerce pack. The store platform is owner work. |
| S13-01 | todo | Document upload. |
| S13-02 | todo | DocAI adapter. |
| S13-03 | todo | Review UI. |
| S13-04 | todo | Slip arithmetic. |
| S13-05 | todo | Placeholder mail. |
| S13-06 | todo | Consented dataset export. |
| S13-07 | todo | Documents agent. |
| S14-01 | todo | IMAP read. |
| S14-02 | todo | Mail send on approval. |
| S14-03 | todo | Calendar. |
| S14-04 | todo | Calendar in the morning brief. |
| S15-01 | todo | iPhone voice. |
| S15-02 | todo | iPhone ambient screen. |
| S15-03 | todo | Watch shell. |
| S15-04 | todo | Android phone client. |
| S15-05 | todo | Device check-ins. |
| S15-06 | todo | Device test checklist. |
| PROC-01 | todo | Procedure schema. |
| PROC-02 | todo | Procedure discovery. |
| PROC-03 | todo | Procedure execution. |
| PROC-04 | todo | Procedure proposals. |
| PROC-05 | todo | Versioning. |
| PROC-06 | todo | Reliability metrics. |
| PROC-07 | todo | Independent verification. |
| PROC-08 | blocked-owner | Local model benchmark needs the home server. |
| EVL-002 | todo | Domain evaluation cases. At least 10 questions per domain are owner work. |
| EVL-004 | todo | Scorecard. |
| EVL-005 | todo | Fine-tune recommendation. |
| S18-01 | todo | Final gate. |
| S18-02 | blocked-owner | Live staging smoke. |
| S18-03 | blocked-owner | EC2 verification table. |
| S18-04 | todo | Update the catalog and current state. |
| S18-05 | todo | Review document. |
| S18-06 | todo | Final pull request stays unmerged. |

## Sprints 12–44

Started 1 Dec 2026 on `sprint/next-foundations`, stacked on `sprint/20-security`.
A row marked started has a local contract and a test. It is not a finished sprint.
Postgres was not run.

| ID | Status | Notes |
|---|---|---|
| GRD-01 | in-progress | Persona file loads at startup and is appended to chat and mood. |
| GRD-02 | in-progress | Context assembler caps sources and fences them. Not wired into the chat turn yet, so the conversation-context helper stays as it is. |
| GRD-03 | blocked-external | Evidence records need the OCR contract on the other product. |
| GRD-04 | todo | Verify step not started. |
| GRD-05 | blocked-owner | `python.run` needs the sandbox node. It is not declared as working. |
| GRD-06 | todo | Router still marks non-chat intents unsupported. `tests/test_router.py` stays. |
| GRD-07 | in-progress | `format_ist` exists. Memory, devices, tasks, and todos do not use it yet. |
| PLN-03 | in-progress | `validate_plan` is tested. The planner still flattens cycles because `test_cyclic_plan_is_flattened_rather_than_deadlocking` requires that. |
| PCC-01 | in-progress | Policy rows are seeded and an existing row is not overwritten. Enforcement is unchanged. |
| RSK-01 | in-progress | Tick, lot, size, stale live data, and the kill switch are pure checks with a stable hash. |
| PRV-01 | in-progress | Inventory counts real tables. Missing stores are not created. |
| TPX-01 | in-progress | A paper proposal is stored as `proposed`. Nothing executes it. |
| LIV-01 | in-progress | A live book is refused. `live_trading_open` stays false. |
| STR-02 | in-progress | Win rate is withheld below 30 trades. |
| MKW-02 | in-progress | A missing price is unavailable, not a move. |
| DAT-01 | in-progress | Unknown dataset ids are refused. Nothing is downloaded. |
| HLT-01 | in-progress | Health signals default off. |
| IMP-01 | in-progress | Zip members with `..` or an absolute path are refused. |
| PROC-01 | in-progress | A reviewed procedure is stored as not executable. |
| FLT-02 | in-progress | The kill switch refuses new dispatch in this process. |
| PRJ-02 | in-progress | Crypto, NSE, and DocAI report unconfigured. |
| SPD-04 | in-progress | Over-budget latency is reported. |
| HS-03 | done | Already the netguard allowlist from sprint 20. |

## Next wave

Started 1 Dec 2026 on `sprint/next-wave`, stacked on `sprint/next-foundations`.
Postgres was not run.

| ID | Status | Notes |
|---|---|---|
| CON-01 | in-progress | Episodes are idempotent. A deleted turn marks the episode stale. A week cites day episodes. |
| CON-03 | in-progress | "I moved to Pune" stays pending. "I feel low" is dropped. |
| CON-04 | in-progress | A missing trading feed is unavailable. One brief per date. |
| PRV-02 | in-progress | Retention decides which rows are due. Episodes are kept. |
| PRV-04 | in-progress | Export refuses provider keys. |
| PRV-07 | in-progress | Sensitive text is excluded from a public-only provider unless consented for export. |
| DOC-05 | in-progress | Three fixture slips match hand totals. |
| DOC-06 | in-progress | The provider request has placeholder names. Values are filled locally. |
| EVL-001 | in-progress | A case needs a rubric, domain, and holdout flag. Holdout stays out of training. |
| KNW-001 | in-progress | Chunks dedupe by hash. Search is a stored-text match. Full-text indexes wait for a Postgres run. |
| WEB-003 | in-progress | Backend choice is SearXNG, then Tavily, then unavailable. No scraping. |
| WKS-01 | in-progress | Push, merge, deploy, and a non-GitHub clone are refused. |
| BIZ-03 | in-progress | A content draft is unpublished. |
| MAIL-01 | in-progress | Mail tools refuse while `JARVIS_MAIL_URL` is blank. |
| VOC-06 | in-progress | Channels share one IST-day session id until a new conversation. |
| PROC-02 | in-progress | A reviewed procedure can be listed and is not executable. |
| PLN-01 | in-progress | The capability roster omits the planner. |
| TRD-02 | in-progress | A disconnected engine has no balance. |
| SPD-05 | in-progress | Today's spend is read from a usage report. |
| LIV-04 | in-progress | The live switch cannot skip the 24-hour cooldown, and applying it stays refused. |
| COV-02 | in-progress | Engine routes are unconfigured. Key management is off. |
| GRD-04 | in-progress | A claim is supported only when a source contains it. |
| UI-markdown | in-progress | Model text is escaped. No new page yet. |
| AGS-01 | in-progress | Projects, tasks, and deliverables are brand-scoped. |
| AGS-02 | in-progress | Lead stage changes append history. |
| AGS-03 | in-progress | Campaigns and content ideas can be stored. |
| AGS-04 | in-progress | Templates and service templates can be stored. |
| AGS-05 | in-progress | Estimate totals are decimal sums. No GST field exists. |
| AGS-06 | in-progress | A metric requires an entered value. |
| AGS-07 | in-progress | Competitors and research notes can be stored. |
| AGS-10 | in-progress | Every agency model is listed as implemented. |
| CON-02 | in-progress | Episode search matches summary text and keeps the date. |
| PRV-03 | in-progress | Delete previews locations, then removes rows. The audit is a count. |
| TPX-04 | blocked-external | Approving a paper proposal still cannot execute. That route is the engine repository. |
| RJ-01 | blocked-external | A research job needs a connected node. |
| HS-01 | blocked-owner | The day-1 runbook has not been run. |

## Sprints 41–44

Started 1 Dec 2026 on `sprint/41-44`, stacked on `sprint/agency-closeout`.
The projects sequence ends at sprint 44. There is no sprint 45 document.
Postgres was not run. Engine repositories and the Lenovo were not called.

| ID | Status | Notes |
|---|---|---|
| STR-02 | in-progress | Expectancy, profit factor and drawdown. Under 30 trades has no recommendation. Currencies are not mixed. |
| STR-03 | in-progress | A resampled paper mean must leave the comparison value outside before it is a finding. |
| STR-04 | in-progress | Narration that introduces a new number is refused. |
| STR-05 | blocked-external | A confirmed change stays unapplied until the engine is connected. |
| MKW-01 | in-progress | NSE hours are 09:00–15:30 IST on weekdays. |
| MKW-02 | in-progress | A missing price or ATR is unavailable. |
| MKW-03 | in-progress | The move score names the rules. Cooldown is two hours unless the score jumps. |
| MKW-04 | in-progress | An advisory has no order fields. |
| MKW-05 | in-progress | A paper proposal is created only when the owner asks. |
| RJ-01 | in-progress | A job must be declared. The command is an argument list. |
| RJ-04 | in-progress | A batch runs one job at a time. Cancel skips the rest. |
| RJ-05 | in-progress | Trade-list figures are labelled as computed here. |
| RJ-06 | in-progress | Twenty or more variants add an overfitting warning. |
| RJ-07 | in-progress | A research result cannot change an engine setting. |
| RJ-02 | blocked-owner | The Lenovo research workspace is not set up. |
| COV-02 | in-progress | Every named route, setting, job and folder has a disposition. Exclusions say why. |
| COV-03 | in-progress | `mode`, `live_orders` and secrets are refused on the settings path. |
| COV-05 | in-progress | Key rotation is off. A value is not stored. The cooldown is 24 hours. |
| COV-08 | in-progress | `india_equity_engine` is excluded until its relation to the NSE engine is recorded. |
| COV-01 | blocked-external | The live inventory script belongs in each engine repository. |
