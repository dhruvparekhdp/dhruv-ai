# Home server status (Lenovo `dhruv-ai`)

Living record. Update it after each runbook step or sprint that touches the Lenovo. Facts only: paste outputs or numbers, not expectations.

## Baseline (1 Dec 2026, read-only check over Tailscale)

| Item | Value |
|---|---|
| Tailnet | `dhruv-ai` 100.71.216.94 |
| OS / kernel | Debian 13 (trixie) / _fill in_ |
| Model | _fill in (`dmidecode`)_ |
| CPU / RAM / disk | i5-1235U, 12 threads / 15 GiB / 452 GB (375 GB free) |
| Boot target | graphical.target |
| Ollama models | qwen3:14b, qwen3:8b, deepseek-r1:8b, llama3.2:3b, kimi-k2.6:cloud (cloud) |

## Day 1 ([runbook](LENOVO-DAY1-RUNBOOK.md))

| Step | Result | Date |
|---|---|---|
| 2 Sleep disabled; battery threshold | | |
| 2 Headless (optional) | | |
| 3 Firewall: tailnet only; SSH verified from Mac | | |
| 4 Docker version; `pg16` healthy; SearXNG JSON results count; reachable from Mac | | |
| 5 Tests: SQLite passed/failed; Postgres passed/failed | | |
| 6 Ollama reachable from Mac | | |
| 6 Benchmark (model: load s, gen tok/s) | | |
| 6 Tool calling (model: called `devices.status`? y/n) | | |
| 7 Datasets downloaded; total size; `PINNED.txt` saved | | |
| 8 Backup taken; restore check passed | | |
| 9 Ollama fallback on EC2 (optional) | | |
