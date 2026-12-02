# Cursor Sprint 16 — Voice and Presence

**Status:** Proposed, 1 Dec 2026 · **Run order:** 21st · **All-in-one stage:** S15  
**Depends on:** Sprints 13 (one thread across clients), 22 (Ambient mode states), 27 (streaming) merged  
**Estimate:** 10–15 engineering days plus device testing [OWNER: Xcode, Android Studio, devices]  
**Rules:** [`CURSOR-SPRINT-RULES.md`](CURSOR-SPRINT-RULES.md) · **Earlier designs:** Sprint 02 (iPhone voice), Sprint 03 (Android), `WATCH4-JARVIS-CAPABILITY-MAP.md`  
**Purpose:** Talk to Jarvis on the iPhone, the Galaxy Watch4 and an Android phone, in one conversation, with Ambient-mode states.

## Starting point (verified 1 Dec 2026)

- **iOS** (`ios/`): chat, todos, approvals, Face ID, Siri/Shortcuts and device reports. **No voice.** The build on the phone is unverified for the latest source.
- **Watch** (`android/wear/`): standalone chat, voice dictation, text-to-speech and keystore.
- **Android phone:** no app module.
- **Telegram:** text only; voice notes are not handled (ROADMAP 2.5).

## Tickets

### VOC-01 — iPhone voice V1 (Sprint 02 design)

- A Voice screen with hold-to-talk.
- Speech framework transcription in the user's language: en-IN, hi-IN, gu-IN, mr-IN, ja-JP where the device supports them.
- Replies spoken with `AVSpeechSynthesizer`, with a stop button.
- An `AVAudioSession` (`playAndRecord`) state machine handling calls, Siri, Bluetooth route changes and backgrounding.
- **No raw audio stored.** Transcripts go into the shared conversation.

**Acceptance:**
- A unit-tested state machine.
- [OWNER] the on-device checklist in `docs/testing/DEVICES.md`.

### VOC-02 — iPhone Ambient screen

The orb states from Sprint 22 (`listening, thinking, speaking, needs-approval, offline`) in SwiftUI, driven by the streaming endpoint (Sprint 27), with contextual cards from the same APIs.

**Acceptance:** snapshot tests per state; device check [OWNER].

### VOC-03 — Watch hardening

On `android/wear`:
- approval prompts (approve or deny with a confirm);
- streaming replies;
- a "new conversation" action;
- offline queueing with honest "sending…" states;
- battery-aware polling.

Health sensors only per Sprint 30.

**Acceptance:** instrumented tests where available; device checklist [OWNER].

### VOC-04 — Android phone client

New `android/app` module, Kotlin and Compose, sharing the API client with wear where practical:
- chat;
- voice (Android `SpeechRecognizer` plus TTS);
- todos and approvals;
- device check-ins (battery, network) feeding `devices.status`.

Passcode and session in the Android Keystore.

**Acceptance:** unit tests; installs on the device [OWNER].

### VOC-05 — Telegram voice notes

1. **Transcribe** voice messages through a speech-to-text provider: Groq's hosted Whisper if Dhruv's key allows, else a local `faster-whisper` on the Lenovo.
2. **Privacy class** checked (BRN-008).
3. **Reply** with text. Optionally with TTS audio later.

**Acceptance:**
- A fixture voice note is transcribed and answered.
- A provider failure says "couldn't transcribe".

### VOC-06 — One conversation, verified across devices

With Sprint 13 CON-05, a question asked by voice on the watch appears in the web app and the iPhone history with its channel icon.

**Acceptance:** API contract tests per channel; device checklist [OWNER].

### VOC-07 — Device test checklists

Add `docs/testing/DEVICES.md`: install, permission prompts, a voice turn per language, interruption cases, approval round-trip and battery use over 1 hour. Results are recorded per release.

## Out of scope

- Wake word and always-listening.
- Phone-number (PSTN) calling.
- Paid Apple push (needs a paid developer account) [OWNER decision].

## Done when

Push-to-talk works on the iPhone, the watch and the Android phone, in Dhruv's languages, in one shared conversation, with checklists recorded.

## Kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-16-VOICE-AND-PRESENCE.md` following `docs/sprints/CURSOR-SPRINT-RULES.md`. Never store raw audio. Device builds and checklists are owner steps; prepare them precisely. Keep all clients on the same API contracts and extend `tests/test_ios_contract.py` for every new field.
