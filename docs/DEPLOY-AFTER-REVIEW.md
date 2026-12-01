# Deploy after review

Development that can be finished in this repository is on the sprint branches for review.
EC2 and Tailscale come after those pull requests are merged. This file is the checklist
for that later pass. Nothing here is run by the application.

## Before the host changes

- Merge the review pull requests. Do not deploy a branch.
- Postgres was not part of the local gate. Run `JARVIS_TEST_DATABASE_URL=postgresql://... pytest -q` on a database you control before calling a stage done.
- Leave live trading closed. Going live is a separate ceremony after four clean paper weeks.

## On the host, after merge

- Confirm Tailscale Funnel reaches only the Jarvis port you intend.
- Chat, a device check-in, and `knowledge.lookup` against the live process.
- `/local/passcode` stays closed when a passcode exists and when a proxy adds `X-Forwarded-For`.
- A reminder and a mission still complete after a process restart.
- SearXNG, the Lenovo day-1 runbook, mail, and the engine repositories stay off until you choose them.
- Do not enable key management.

## Still outside this repository

- Crypto engine and NSE engine pull requests, including paper execute.
- DocAI extraction in the OCR repository.
- Wikipedia downloads, model pulls, and Ollama.
- Owner-written evaluation questions, export zips, and the e-commerce platform choice.
- AWS settings, GitHub settings, IMDSv2, and the restore drill.
