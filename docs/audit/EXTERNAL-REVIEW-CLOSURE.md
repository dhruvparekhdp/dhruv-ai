# External review closure

Recorded 1 Dec 2026 against the findings named in Sprint 20. Postgres was not run in this session.

| Finding | Status | Evidence |
|---|---|---|
| Local passcode page trusts the peer address | fixed | `tests/test_local_passcode.py` plus `X-Real-IP` in the same check |
| SSRF outside `web.fetch` | fixed | `app/core/netguard.py`, `tests/security/test_hardening.py` |
| Empty memory scope means every scope | fixed | omitted search is user and project only |
| Telegram token in httpx logs | fixed | httpx and httpcore log at WARNING and the redaction filter covers `bot<digits>:<token>` |
| `extract_document` reads any path | fixed | jail under `JARVIS_UPLOAD_DIR` |
| Provider key regenerated when the file is missing | fixed | `key_state()` returns `unreadable` and `/ready` reports it |
| `Budget.max_depth` unused | fixed | `MissionScheduler.admit_follow_up` |
| Watcher `interval_seconds` unused | fixed | `run_watchers` skips a watcher still inside its interval |
| Hard-coded JWT secret | verified not applicable | no JWT code in this tree |
| Node shell and path safety | moved | Sprint 08 SKL-001, still open on this branch |
| IMDSv2 | blocked-owner | AWS settings are not changed from here |
| gitleaks and pip-audit | not run | those tools are not installed in this environment |
