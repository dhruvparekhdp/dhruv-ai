# Wave report — the next ticket in each remaining sprint

**Date:** 1 Dec 2026
**Branch:** `sprint/next-wave`, stacked on `sprint/next-foundations`
**Database:** SQLite only. Postgres was not run. No stage tag.

This continues the local starts. It does not finish the 15+ sprints.

| Sprint | Ticket | What landed |
|---|---|---|
| 13 Continuity | CON-01, CON-03, CON-04 | Episodes, pending candidates, one brief per day |
| 28 Privacy | PRV-02, PRV-04, PRV-07 | Retention rules, an export that refuses keys, sensitive-text tags |
| 17 Documents | DOC-05, DOC-06 | Salary totals and placeholder filling |
| 11 Evals | EVL-001 | Case schema. Holdout cases stay out of training. The question sets are still owner work |
| 10 Packs | KNW-001 | A chunk store. No repository was ingested |
| 09 Search | WEB-003 | Backend selection. SearXNG is not deployed and nothing is scraped |
| 14 Workshop | WKS-01 | Publish and path-escape refusals. No clone runs |
| 15 Business | BIZ-03 | An unpublished draft |
| 19 Mail | MAIL-01 | Closed until `JARVIS_MAIL_URL` is set |
| 16 Voice | VOC-06 | A shared IST-day session id. No device build |
| 18 Procedures | PROC-02 | A list of reviewed procedures |
| 25 Planner | PLN-01 | A capability roster |
| 26 Copilot | TRD-02 | Unavailable when the engine is not connected |
| 27 Cost | SPD-05 | Spend read from an existing usage report |
| 38 Go-live | LIV-04 | Cooldown state machine. Applying the switch still refuses |
| 44 Coverage | COV-02 | Engines unconfigured, key management off |
| 12 Grounded | GRD-04 | Claim check against source text |
| 22 UI | markdown escape | HTML is escaped. No new screen |
| 32 Agency | AGS-10 | The 15 missing entities are named. Their stores are not built |
| 43 Research | RJ-01 | Refused without a node |
| 23 Home server | HS-01 | Day 1 is not run |

Tests: `tests/test_sprint_wave.py`.
