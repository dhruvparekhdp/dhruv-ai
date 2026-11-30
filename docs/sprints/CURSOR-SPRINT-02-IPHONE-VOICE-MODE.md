# Cursor Sprint 02 — iPhone voice mode

> **Moved to Sprint 16 (voice and presence) per [`MASTER-PLAN.md`](../MASTER-PLAN.md), 1 Dec 2026. Use as input when Sprint 16 is written.**

**Status:** Planned after Sprint 01  
**Estimated effort:** 5–8 engineering days, including a real-device pass  
**Product decision:** “Call Jarvis” means an in-app, foreground voice conversation. A PSTN/carrier phone number is a separate future product.

## Outcome

From the native iPhone app, the user can start a voice session, speak a turn, see the recognized transcript, hear Jarvis’s response, interrupt/stop playback, and end the session. The feature uses the existing authenticated command endpoint and existing chat history. It does not keep the microphone open in the background.

## V1 interaction

1. Add a Voice entry point beside the existing chat view.
2. On first use, explain why microphone/speech access is needed and request iOS permissions only when the user starts voice mode.
3. Start with **push-to-talk**: hold/tap to record one utterance, release/stop to submit it. Show Listening, Processing, Speaking, and Error states.
4. Display the recognized text before or as it is submitted; let the user cancel a mistaken transcript.
5. Send recognized text using the current authenticated Jarvis command API. Append the user transcript and Jarvis text reply to the same conversation.
6. Speak Jarvis’s returned text with `AVSpeechSynthesizer`. Provide Stop response and End session controls; do not speak if the user has muted voice output.
7. If microphone or speech recognition permission is denied/unavailable, explain how to enable it and offer normal text chat.

## Technical direction

- Inspect `ios/Jarvis/Core/JarvisClient.swift`, current auth/session handling, chat models, deployment target, and Xcode project configuration before editing.
- Use Apple Speech APIs for on-device/live recognition where the current OS and language support it. Make the recognition implementation replaceable because availability and language support vary by iOS version. Do not claim fully on-device transcription unless the selected recognizer confirms that capability.
- Use `AVAudioSession` configured for simultaneous recording and playback, and `AVSpeechSynthesizer` for initial text-to-speech output.
- Implement an explicit audio state machine. Serialize audio-session changes and always stop/release capture when the session ends or an error occurs.
- Keep the existing command endpoint for V1. It returns a completed text response, so V1 is turn-based and has network/model latency; it is not full-duplex streaming audio.
- Default to not retaining raw audio. Keep recognized text in chat according to the app’s existing conversation retention behavior. Do not log transcripts, API credentials, or audio buffers.
- Respect current authentication and server URL configuration; do not embed model provider keys in the iOS app.

## Device and interruption behavior

Handle microphone permission denied/revoked, speech unavailable, network timeout, server error, app backgrounding, incoming phone call/Siri interruption, audio route changes, Bluetooth/headset disconnect, and repeated taps. Each path must stop the microphone and leave the user able to return to text chat. On interruption, pause speech and require an intentional resume; do not auto-reopen capture.

## Acceptance criteria

- A user can complete a push-to-talk exchange on a real connected iPhone using the existing account and server configuration.
- Transcript and Jarvis response appear in conversation, and spoken output matches the returned text.
- Stop response ends speech promptly; End session stops recognition, releases the audio session, and leaves no active recording indicator.
- No microphone capture starts before explicit user action or continues after ending the session/backgrounding the app.
- Permission denial and unsupported language/device conditions show useful guidance plus a working text-chat path.
- Incoming audio interruption and route change do not crash the app or leave capture active.
- API/provider secrets and raw audio are not written to logs or persistent storage.
- Xcode build succeeds for the project's deployment target and the acceptance pass is recorded on the physical device, not only in Simulator.

## Out of scope for V1

- Wake word, always-on listening, background microphone use, or unsolicited speech.
- Real-time voice model APIs, streaming server responses, simultaneous full-duplex conversation, or barge-in while Jarvis is still generating.
- PSTN/carrier calls, phone numbers, call recording, or telephony billing.
- Uploading or retaining raw audio for analytics/training.

## V1.1 follow-up: hands-free streaming

Only after V1 is stable on-device, design a versioned authenticated streaming endpoint. It should support partial transcript/response events, cancellation, backpressure, server-side timeouts, reconnect rules, and explicit audio retention policy. Measure first-audio latency, interruption latency, network usage, battery use, and recognition error rate before selecting a hosted real-time provider. Add barge-in after client/server cancellation is reliable.

## Cursor kickoff prompt

> Implement `docs/sprints/CURSOR-SPRINT-02-IPHONE-VOICE-MODE.md` after Sprint 01. Inspect the actual iOS target and chat/auth flow first. Build a foreground push-to-talk mode using Apple speech recognition, the existing authenticated Jarvis command API, and native speech synthesis. Add an explicit audio state machine, transcript review/cancel, stop/end controls, permission fallbacks, and handling for interruptions/background/route changes. Do not add wake-word/background capture, PSTN calling, provider secrets, or a new streaming backend in V1. Preserve all unrelated working-tree changes. Build and verify on the connected physical iPhone, document the iOS/device version and manual acceptance results, and do not deploy server changes unless the current API proves insufficient.

