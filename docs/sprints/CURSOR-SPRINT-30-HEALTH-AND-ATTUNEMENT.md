# Cursor Sprint 30 — Health and Attunement Signals (opt-in)

**Status:** Proposed, 1 Dec 2026 · **Run order:** 24th  
**Depends on:** Sprints 16 (watch and phone clients), 28 (privacy, sensitive categories) merged  
**Estimate:** 6–9 engineering days plus device testing [OWNER]  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Sources:** `VISION.md` (attunement), `WATCH4-JARVIS-CAPABILITY-MAP.md` (W1–W3), D-013 (iPhone reports only)  
**Purpose:** Jarvis notices when Dhruv is tired or stressed, and adjusts reminders and tone. It uses only signals he explicitly turns on, is kept private, and **never diagnoses**.

## Starting point (verified 1 Dec 2026)

- **Mood:** check-ins exist (1–5 with a note) and a trend.
- **iPhone:** reports battery and similar through Shortcuts automations and the app (D-013).
- **Watch:** a voice shell exists; sensors and tiles are not built (`WATCH4-JARVIS-CAPABILITY-MAP.md`).
- **Health category:** health data is sensitive (brain plan): never sent to `public-only` providers and never auto-written as memory.

## Tickets

### HLT-01 — Consent and settings

A Health page lets Dhruv turn on individual signals:
- sleep duration;
- steps;
- resting heart rate;
- workouts;
- screen-time Focus states.

Each has a retention period (default 30 days). Everything is off by default.

**Acceptance:** a disabled signal is rejected by the API even if a client sends it.

### HLT-02 — Watch4 signals (W1–W2)

Health Services on Wear OS: daily steps, sleep sessions and resting heart rate as daily summaries, not raw streams, posted as device reports with `category: health`.

**Acceptance:** unit tests on the summariser; device check [OWNER].

### HLT-03 — iPhone Health through Shortcuts

A documented Shortcuts automation, run each morning, posts yesterday's sleep and steps to the check-in API (no HealthKit entitlement needed). The app shows the setup steps.

**Acceptance:** API tests; Shortcut steps documented in `docs/testing/DEVICES.md`; device check [OWNER].

### HLT-04 — Attunement in context

With the setting on, the context assembler (Sprint 12) adds **one** line from deterministic rules, for example "slept 5h (usual 7h); 3 days of low mood". Rules:
- the tone adapts;
- reminders that are not urgent can be deferred (Jarvis offers, never decides);
- no medical claims.

The line goes only to `private-ok` providers or the local model.

**Acceptance:**
- Rule tests.
- A privacy routing test.
- A prompt test: Jarvis never states a diagnosis (Sprint 11 case).

### HLT-05 — Morning brief section

"You slept 6h 10m; steps yesterday 8,200", from Python, only when enabled.

**Acceptance:** section tests, including an "unavailable" state.

### HLT-06 — Safety wording

When signals or mood stay low for 7 or more days, Jarvis says plainly, once a week at most, that talking to a person could help. Dhruv can switch this off. It is never alarmist, and never a diagnosis.

**Acceptance:** frequency cap test; the wording is reviewed by Dhruv [OWNER].

## Out of scope

- Medical advice or diagnosis.
- Continuous raw sensor streaming.
- Sharing health data with anyone.

## Done when

Opted-in signals shape tone and the brief privately, with retention and deletion working, and nothing leaves to providers not cleared for private data.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-30-HEALTH-AND-ATTUNEMENT.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Everything is opt-in per signal; health data is a sensitive category and never goes to a `public-only` provider. No diagnosis language anywhere.
