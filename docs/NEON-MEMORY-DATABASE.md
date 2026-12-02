# Dhruv AI memory database on Neon

## Current layout

- `jarvis-ec2` remains the core application project and its primary `DATABASE_URL`.
- `dhruv-ai-memory` is a separate Neon Free project in AWS Asia Pacific 2 (Sydney). Its default `neondb` database is reserved for durable user/project memory.
- Neon Free storage is 1 GB per project, subject to the account-wide allowance. Separate databases inside one Neon project share that project's storage allocation.
- The new memory project is empty. No ChatGPT conversation dataset has been copied to it, and no new database credentials have been installed on EC2.

## Application wiring

The local application changes add `MEMORY_DATABASE_URL`. When set, only `app.memory.store` uses that connection; other app state continues to use `DATABASE_URL`. When unset, memory stays in the primary database. Startup initializes the memory schema, and `/ready` reports whether both configured stores are reachable.

The chat orchestrator retrieves relevant `user` and `project` scope entries and adds a size-limited context block to the current model prompt. It skips `private` and low-confidence rows, never searches mission scope for ordinary chat, and marks retrieved content as reference data rather than instructions. This is retrieval-augmented prompting, not fine-tuning. A configured external model provider will receive the selected non-private context with the prompt.

## Deployment sequence

1. Review local changes and deploy the code that adds `MEMORY_DATABASE_URL` support.
2. Obtain a connection string for the `dhruv-ai-memory` production branch and `neondb` in Neon. Keep it out of chat, repository files, and shell history.
3. Add it as `MEMORY_DATABASE_URL` in the EC2 service's protected environment file. Keep the existing `DATABASE_URL` unchanged.
4. Restart the service and inspect `/ready`; require both `database` and `memory_database` to report `ok`.
5. Run `python -m scripts.import_context_dataset` as a dry run. Only records marked `approved` with `normal` sensitivity are eligible. Review the printed keys before using `--apply`.
6. Verify a memory-backed question through the authenticated app and check `/health` for the actual configured model engine. If only Echo is available, configure a real model provider before expecting reasoning.

## Data rules

- The curated dataset in `data/dhruv-ai-conversation-lab/` was authored from this conversation and repository files. It is not a full ChatGPT account export.
- Raw chat transcripts, voice recordings, credentials, and unrelated browser or account history are not included.
- `memory-seed.jsonl` entries are proposals and are excluded from import until individually changed to `approved` after review.
- The old EC2 health observation is time-stamped and private; it remains a local proposal and is excluded from import.
- Non-private memories selected for a response may be sent to the configured model API. Private entries are excluded by the local retrieval code.
