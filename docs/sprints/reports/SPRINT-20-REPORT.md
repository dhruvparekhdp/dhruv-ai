# Sprint 20 report

Branch `sprint/20-security`. Not merged. Not deployed.

## Done

- SEC-01: `app/core/netguard.py` pins DNS and refuses private, loopback, link-local, CGNAT, metadata, and IPv6 unique-local targets. `web.fetch`, `http.check`, watchers, provider save/test, knowledge lookup, Telegram, and reminders use it. The adapter client pins its base URL before connecting. `JARVIS_NET_ALLOW` is the only private exception.
- SEC-02: `/local/passcode` also refuses `X-Real-IP`. The earlier loopback and passcode checks stay.
- SEC-03: an omitted memory search is user and project only. Chat cannot read mission scratch. A mission agent searches only its `memory_scopes`.
- SEC-04: `httpx` and `httpcore` log at WARNING. The redaction filter covers bot tokens, bearer values, database URLs, and configured provider keys.
- SEC-05: `extract_document` reads only `JARVIS_UPLOAD_DIR`.
- SEC-06: a missing key file is not regenerated when provider rows exist. `/ready` reports `provider_keys`.
- SEC-07: `admit_follow_up` refuses depth past `Budget.max_depth`. The unused `ApprovalRequired` exception is gone.
- SEC-08: a watcher is checked only after its `interval_seconds`.
- SEC-09: `tests/security/test_hardening.py` and `docs/architecture/permission-matrix.md`.
- SEC-10: `docs/audit/EXTERNAL-REVIEW-CLOSURE.md`. JWT fallback is verified not applicable.
- SEC-11: `.gitignore` now covers `data/`, `tmp/`, `output/`, and `*.zip`. gitleaks and pip-audit were not run; those tools are not installed here.

## Tests

SQLite: `tests/security/test_hardening.py` 9 passed, plus the memory, OCR, adapter, knowledge, and auth tests that this change touches. Ruff and mypy baselines match. The baseline lost the removed `ApprovalRequired` finding and the OCR pathlib findings that moved into a synchronous helper, and the tool-handler lines were updated for the new signatures.

Postgres was not run. `JARVIS_TEST_DATABASE_URL` is unset and this machine has no Postgres server. No stage tag is set.

## Owner steps still open

- S1-12 IMDSv2 on the EC2 instance.
- S0-05 live smoke.
- Node shell allowlist and the live node bypass test (Sprint 08 SKL-001), which this sprint does not include.
- Install and run gitleaks and pip-audit on a machine that has them.

## Next

Sprints 12–39 are now in `docs/sprints/`. Their implementation is not in this pull request. Sprint 21 is the next code sprint and needs the owner for AWS and GitHub settings.
