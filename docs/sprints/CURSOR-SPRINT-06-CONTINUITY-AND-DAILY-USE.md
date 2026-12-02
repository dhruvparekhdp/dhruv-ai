# Cursor Sprint 06 — Continuity and dependable daily use

**Status:** Stage 0 recorded. Continuity reused. Briefing delivery added. Not deployed.

## Stage 0 — source of truth

| Check | State | Evidence |
|---|---|---|
| Shell execution stays approved and on a node | Confirmed | `shell.exec` is `DANGEROUS` and `requires_node`. This sprint does not grant it. |
| Nodes dial out | Confirmed | `app/nodes/gateway.py` accepts sockets the node opened. No new dispatch. |
| Watcher SSRF | Confirmed open, not widened | Watchers still GET a configured URL and follow redirects. The briefing reads stored watcher state and does not fetch. |
| Mission recovery | Unchanged | No mission-recovery code in this sprint. |
| Portfolio chat data | Blocked for the briefing | No verified fresh portfolio read is wired in. Those sections say unavailable. |
| Server-side session history | Shipped on `cursor/brain-continuity` | `context.assemble` reads telemetry for that session. The client does not submit it. |
| Memory scope isolation | Shipped on PR 30 | Omitted scope does not search every mission. |
| Reviewable memory | Shipped on `cursor/brain-continuity` | Accept, reject, correct, and delete stay explicit. |
| Briefing clock | Was unused | `briefing_due` existed and nothing called it. The schedule now does, only when `JARVIS_BRIEFING=1`. |
| Timezone and quiet hours | Confirmed | Asia/Kolkata. Quiet hours are `[start, end)`. |
| Telegram destination | Confirmed | Owner chat, and only when the bot token and chat id are both set. |
| Production settings | Not changed | No deploy and no host env edit. |

Postgres was not run. There is no local server, `psql`, or Docker in this workspace.

## What this branch adds

- The current user message is stated to override conflicting history and memory.
- One briefing per IST day, claimed before send, including after a failed send.
- Quiet hours delay the send and do not use up the day.
- Due todo titles and watcher state are included. Notes and watcher URLs are not.
- `GET /api/v1/briefing` returns delivery status, not the briefing text.

## Not done

- A live market or portfolio section. Left unavailable on purpose.
- Watcher URL allowlisting.
- Production enablement. Set `JARVIS_BRIEFING=1` only through the normal host rollout.
