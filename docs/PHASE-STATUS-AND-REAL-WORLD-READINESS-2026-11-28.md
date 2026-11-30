# Jarvis phase status and real-world readiness

> **Absorbed into [`MASTER-PLAN.md`](MASTER-PLAN.md) (1 Dec 2026): safety → Sprint 08, operations → O-1 to O-5, voice → Sprint 16.**

**Snapshot:** 28 Nov 2026  
**Purpose:** Reconcile the roadmap with the current repository and live product behavior, list what remains for everyday use, and plan voice interaction on iPhone.

## Executive summary

Jarvis is beyond a basic chat prototype: it has a deployed authenticated web app, Groq-backed chat, a native iOS client in the repository, Postgres-backed state, a mission/agent/tool system, memory, a PC-node protocol, scheduled-job code, Telegram integration, and read-only Crypto/NSE adapters with paper/shadow outcome math.

It is not yet a dependable everyday assistant. The most visible gap is the screenshot scenario: Groq answers, but `/api/v1/command` sends ordinary chat through a text-only orchestrator. The system prompt and intent router still describe Phase 1 and refuse trading requests. The `portfolio_analyst` and read-only trading tools are available to the mission runner, not the normal chat turn. Separately, the trading contract contains performance and position data but no account balance/equity field. Jarvis cannot truthfully return a “combined paper balance” until the source contract provides that number.

There is no meaningful single percent-complete figure. The phases overlap, some are intentionally deferred, and the October/November roadmap documents disagree with current code. A better estimate is **four prioritized implementation sprints for a solid daily-use foundation**, followed by optional months of Android, vision, deeper memory, and OS packaging work.

## What is working now

| Area | Current evidence | State |
|---|---|---|
| Public Jarvis web app | HTTPS on EC2, passcode/session auth, Postgres reported healthy | Live; single-host deployment |
| Model provider | Groq was observed returning a real answer in the supplied screenshot; the key test page is deployed | Working when provider accepts the key |
| iOS client | Native app source includes chat, todos, approvals, Face ID, Siri/Shortcuts, device reports, and provider settings | Source exists; each new Swift change still needs an Xcode build/install on the phone |
| Missions and agents | `app/missions/`, `app/agents/`, approval and budget paths | Core exists; recovery and execution safety need hardening |
| Trading read path | Versioned GET-only Crypto/NSE adapters, typed contract, separate paper/shadow analytics | Partial product integration; not connected to direct chat |
| Voice | No microphone capture, speech recognition, audio response, or call UI in the iOS app | Not started |

The current live service log reported `JARVIS_SCHEDULE` disabled. That means scheduled reminders/watchers should be treated as unverified or inactive on the deployed host until enabled and exercised.

## Phase-by-phase status

| Phase | Status | Remaining work |
|---|---|---|
| P0 — Host baseline | **Mostly deployed, operational checks remain** | Stable DNS/static address, backup and restore drill, deployment rollback, alerting, confirm schedules and watchdogs are enabled. Current service is a single EC2 host. |
| Phase 1 — Foundation | **Core shipped** | Correct the stale Phase 1 prompt/router claims. Improve user-visible provider/data error reporting and verify recovery flows. |
| Phase 2 — Orchestration substrate | **Core shipped; hardening remains** | Reconcile/resume missions after restart, handle approvals across restart, make side effects idempotent, audit tool execution, close direct-node permission gaps. |
| Phase 2.5 — Device, Telegram, presence | **Partially shipped** | iOS source and device reporting exist; Telegram inbound and approval callbacks exist. Confirm on-device build, bot configuration, scheduled delivery, and real approval round-trip. Fleet heatmap and voice messages remain. |
| Phase 2.6 — Memory search | **Core shipped** | Episodic summaries and conflict/supersession handling are separate future work. Review scope defaults and retention before relying on memory across sensitive missions. |
| Phase 3 — PC node | **Protocol/core shipped; desktop work remains** | `shell.exec` still uses `shell=True` with a first-token allowlist. Add screenshot, `fs.move`, Files/System/Terminal UI, provisioning automation, and node-loss recovery only after execution boundaries are safe. |
| Phase 3.5 — Fleet hardening | **Not complete** | Network segmentation, centralized logs, backups, kill switch, secret distribution, and wake-on-LAN. |
| Phase 4 — Android companion | **Not started** | Android node and local task queue; defer until PC-node trust and sandboxing are sound. |
| Phase 5 — Vision automation | **Not started** | Screenshot storage/retention and act→verify loop. Requires a safe screenshot path and desktop-control safeguards. |
| Phase 5.5 — Episodic memory | **Not started** | Build dated episodes, nightly consolidation, supersession, and pruning. |
| Phase 5.6 — Procedural memory / skills | **Not started** | Save reviewed successful mission flows as editable, permission-bounded skills. |
| Phase 6 — Voice and presence | **Partial substrate, voice UX not started** | Scheduler and local Ollama engine code exist, but voice capture, transcription, TTS, streaming, interruption handling, and an iPhone voice screen do not. Scheduled jobs are disabled on the live service at this snapshot. |
| Phase 7 — JarvisOS | **Not started** | Ansible baseline and reproducible Debian image. Do this only after host provisioning is reliable. |
| Phase 8 — Trading | **Read-only foundation shipped; requested user flow incomplete** | Crypto/NSE GET adapters, typed envelopes, and closed-trade outcome math exist. Direct-chat portfolio reporting and account balance/equity data are missing. Live order execution is intentionally out of scope. |

## Why the screenshot answer says “Phase 1”

The screenshot is a model response, not a Groq connectivity failure. Current code explains it:

1. `POST /api/v1/command` calls `orchestrator.run_turn()` directly.
2. The chat intent router recognizes trading language, but `is_supported()` only accepts `PERSONAL_CHAT`.
3. `BASE_SYSTEM_PROMPT` still says Jarvis is in Phase 1 and has no trading tools.
4. `portfolio_analyst` and `trading.crypto.*` / `trading.nse.*` tools are wired for missions, not the chat endpoint.

The correct fix is a narrow, read-only portfolio path for chat, not permission for general chat to call arbitrary tools.

There is a second data gap: the current trading contract exposes positions, P&L, and performance, but does not define a paper account balance or equity value. Net closed-trade P&L can be computed by the existing analytics; account balance must come from an explicit source field or remain “not provided.” Crypto and NSE values must stay separate by currency (for example USDT and INR), and paper and shadow books must never be silently combined.

## Real-world gaps to close before expanding autonomy

### P0 — Execution safety and recovery

- The PC agent executes `shell.exec` with `shell=True`; its allowlist checks only the command’s first token. Shell metacharacters can bypass that boundary.
- The direct `/api/v1/nodes/dispatch` route does not call the tool permission/approval policy. Authenticated direct actions should still use the same risk checks or a deliberately narrower, typed endpoint.
- Startup reconciles mission rows, but does not restart every recoverable non-terminal mission. An approval can be decided after a process restart without a waiting runner.
- Node heartbeats and stale cutoffs exist, but loss of a node does not yet reliably reschedule the task elsewhere.
- `web.fetch` must reject loopback, link-local, private, and cloud metadata addresses, including after redirects.

These are based on the current checked-in paths and the Nov 6 audit; Cursor should re-check each before changing it because security work may have landed since that audit.

### P1 — Trustworthy answers and data

- Connect natural language to the typed portfolio service/agent with read-only access only.
- Define exact balance semantics with the source apps: cash, current marked equity, open-position unrealized P&L, and realized P&L must be distinct fields.
- Show each source’s mode, currency, data timestamp, freshness, and partial/unavailable state.
- Do not sum currencies or claim a complete history when pagination is truncated.
- Show whether an answer used Groq/Gemini or Echo, and expose actionable provider failures rather than silently implying all requests worked.

### P1 — Reliability and operations

- Enable and verify the scheduler jobs on EC2; configure the actual URLs and notification channel.
- Automate database and encryption-key backups, and perform a restore drill. The provider encryption key is separate from the database and is required to recover saved keys.
- Add a stable hostname and deployment procedure with health gates and rollback. The current public URL is tied to the EC2 address; a changed address would break clients and bookmarks.
- Add basic service-level monitoring: uptime, stale Crypto/NSE feeds, missed scheduled jobs, provider failures, disk pressure, backup age, and restart loops.
- Set spend/rate budgets for every enabled provider and show cost/usage before it becomes a surprise.

### P2 — Useful mobile interaction

- Build/install the latest iOS source on the connected iPhone; keep the free-team weekly signing limit in mind.
- Add voice mode as a first-class iOS screen with explicit microphone permission, transcript, listening/speaking/error states, and a clear end-session button.
- Decide retention: default to sending recognized text to Jarvis and not storing raw audio.
- Handle phone calls, Siri interruptions, Bluetooth/headset route changes, weak network, permission denial, and app backgrounding.

### Deferred product surface

Android, desktop GUI automation, visual verification, episodic/procedural memory, and JarvisOS remain substantial future work. They are not blockers for a safe read-only portfolio assistant or basic iPhone voice mode.

## “Call Jarvis” — recommended product plan

Assumption: “call” means a call-like voice session **inside the iPhone app**, not a regular carrier phone number.

### V1 — In-app voice mode (foreground, explicit user control)

- Add **Voice** beside Chat, with Start/End, hold-to-talk, mute, transcript, speaking indicator, and Stop response.
- Use iOS Speech transcription and native `AVSpeechSynthesizer`; send recognized text through the existing authenticated command endpoint. Keep the text transcript in the same chat history.
- Start with push-to-talk. It avoids an always-open microphone and gives a predictable user-controlled turn boundary. Keep the app foregrounded; no wake-word or background recording in V1.
- Add onboarding permission explanations and graceful fallback to text when speech is unavailable or denied.
- Add an audio-session state machine for speaker/receiver/Bluetooth changes and interruptions. Log only non-sensitive timing/error metadata, not raw audio.

### V1.1 — Hands-free conversational session

- Add automatic end-of-speech detection, barge-in (user can interrupt Jarvis), cancellation, and streaming partial transcript/response.
- This needs a streaming backend contract; the current command call returns a whole text response and is not a live audio call.
- Measure first-word latency, turn latency, transcription errors, battery, and data use on the real iPhone before choosing hosted speech or real-time model services.

### Later — actual phone-number calls (optional)

Treat PSTN calling as a separate feature with a telephony provider, phone-number cost, verified caller identity, consent, recording policy, and a server-side call webhook. It is not needed for “talk to Jarvis from the app.”

Apple’s Speech framework supports speech recognition/transcription, `AVSpeechSynthesizer` can speak and stop queued utterances locally, and `AVAudioSession`’s `playAndRecord` category is intended for simultaneous voice input/output. Those primitives support the staged in-app approach; they do not create a carrier phone call by themselves. See [Speech](https://developer.apple.com/documentation/speech/), [AVSpeechSynthesizer](https://developer.apple.com/documentation/AVFAudio/AVSpeechSynthesizer), and [AVAudioSession playAndRecord](https://developer.apple.com/documentation/avfaudio/avaudiosession/category-swift.struct/playandrecord).

## Recommended delivery order and rough effort

Estimates are one developer’s engineering days, excluding waits for changes in the separate Crypto/NSE repositories or Apple signing issues.

| Sprint | Outcome | Estimate | Why this order |
|---|---|---:|---|
| S0 — Safety and operability | Close shell/dispatch gaps; repair mission recovery; verify backup/restore and scheduler; update false Phase 1 claims | 4–7 days | Publicly reachable autonomous tooling needs a safe execution boundary before broader reach |
| S1 — Portfolio assistant | Direct chat answers read-only Crypto+NSE paper questions with separate currencies, source timestamps, missing balance called out, and tested stale/unavailable behavior | 4–7 days plus source API changes if balance is absent | Resolves the exact screenshot and makes existing trading work useful |
| S2 — iPhone voice V1 | Foreground voice mode, push-to-talk, transcript, local speech playback, interruption handling, installed and tried on device | 5–8 days | Adds a real mobile call-like use without a telephony dependency |
| S3 — Production readiness | Stable hostname, deployment rollback, backup restore drill, monitoring, schedule enablement, spend/rate controls | 4–6 days | Makes daily use dependable |

That is roughly **3–5 weeks** of focused work for these four deliverables, with schedule risk around the two external trading services, the public EC2 setup, and iOS build/signing. Phases 4, 5, 5.5, 5.6, and 7 are not included in that estimate.

## Source documents that need reconciliation

- `docs/ROADMAP.md` is the broad feature list and explicitly marks Phase 3 as core-only.
- `docs/PLAN.md` (October) and `docs/RESTART-PLAN.md` (October) contain older “done/partial” labels and test counts.
- `docs/audit/dhruv-ai-baseline.md` is a Nov 6 audit; treat its security findings as high-priority leads, then re-check current code.
- This status report is the Nov 28 snapshot. Update the roadmap and handoff documents when a sprint actually ships; do not infer completion from a plan.

