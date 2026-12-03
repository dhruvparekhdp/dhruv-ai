# Marathon ledger

Updated 4 Dec 2026 on `dev/marathon`. A ticket is `done` only when its acceptance tests pass. `done-local` means the code and localhost fixtures pass, and the live step is still open. `pending` is not built.

Postgres 16 is not installed on this Mac (`psql` and `brew` are absent). Storage tickets below were run on SQLite only. P0-3 stays open until:

```bash
brew install postgresql@16 && brew services start postgresql@16
createuser -s jarvis && createdb -O jarvis jarvis_test
JARVIS_TEST_DATABASE_URL=postgresql://jarvis@localhost:5432/jarvis_test .venv/bin/python -m pytest -q
```

## Phase 0

| ID | Status | Evidence | Remaining live step |
|---|---|---|---|
| P0-1 | done | `221a89f` | — |
| P0-1b / SB-01 | done-local | `c8cf133`, `tests/test_schema_reconcile.py` | Re-run that test on Postgres 16 |
| P0-2 | done | `tests/test_decision_ids.py`. D-058 recorded. D-044–D-050 stay reserved (D-051). Sprint 45's vault note used D-060; that id is public web reads. The vault decision takes the next free id when SB-03 lands | — |
| P0-3 | pending | Postgres client is not installed | Install and run the suite as above |
| P0-4 | done | `ff21ac9`, `tests/test_openapi_contract.py` | — |
| P0-5 | done-local | Context fence is on the chat turn (`tests/test_chat_context_fence.py`). Person-facing `created_at` / `updated_at` render in IST (`tests/test_person_times.py`). A cyclic plan is re-planned once and not flattened (`tests/test_missions.py`) | — |
| P0-6 | done | This file | — |

## Not built in this session

These ids are still `pending`. They were not started, so they are not `done-local`.

**W1.** SKL-001 completion, S1-13, PCC-02–PCC-06, PCC-09, GRD-05, HS-04, FLT-02–FLT-04, WKS-01–WKS-06, RJ-02, RJ-03.

**W2.** GRD-03, GRD-04, GRD-06, BRN-002, BRN-008, SKL-004–SKL-009, CON-02, CON-05–CON-07, PLN-01–PLN-06 (except the re-plan in P0-5), SPD-01–SPD-03, SPD-06, SB-02–SB-09. SB-10 stays an owner step.

**W3.** KNW-002–KNW-006, DAT-01–DAT-07, EVL-002–EVL-005, SKL-012.

**W4.** BRN-004–BRN-006, SKL-003, TRD-01–TRD-06, PRJ-02–PRJ-04, PRJ-06, PRJ-07, CRY-05, CRY-07, NSE-06, NSE-07, RSK-02–RSK-07, TPX-02–TPX-09, STR-02–STR-05, MKW-01, MKW-03, MKW-05, MKW-06, MKW-08, RJ-04–RJ-09, RJ-11, COV-02, LIV-01–LIV-03, LIV-05, LIV-07.

**W5.** Sibling repos were not branched. Crypto: PRJ-01, PRJ-05, CRY-01–CRY-04, CRY-08, BRN-003, BRN-007, STR-01, STR-06, TPX-04, MKW-04, RJ-01, COV-01, COV-03, COV-04. NSE: NSE-01–NSE-05, NSE-08, plus the shared engine tickets. DocAI: OCR-01–OCR-04, DOC-03.

**W6.** UI-01–UI-18, PCC-07, and the trading, projects, coverage, data, and documents pages.

**W7.** AGS-01–AGS-10, BIZ-01–BIZ-05, BIZ-07.

**W8.** DOC-01, DOC-02, DOC-04, DOC-07, DOC-08, MAIL-01–MAIL-05, PRV-01, PRV-03, PRV-05, IMP-02–IMP-07, HLT-01, HLT-03–HLT-06, VOC-05.

**W9.** OPS-01, OPS-02, OPS-04–OPS-08, OPS-11, HS-01, HS-02, HS-07, HS-08, FLT-07.

**W10.** SEC-09–SEC-11, the test-quality pass, SKILLS-CATALOG refresh.

**Sprint 46.** SEC-V01–SEC-V04.

**Sprint 47.** DATA-01–DATA-03.

**Sprint 48.** CMP-01–CMP-03.

**Sprint 49.** OS-01–OS-03.

## Counts

SQLite, this session, on the tests named above: decision ids, schema reconcile, OpenAPI contract, HTTP surface, missions, memory, todos, devices, and work tasks passed. The full `make check` and the Postgres run were not completed after P0-5. Do that before calling the branch green.
