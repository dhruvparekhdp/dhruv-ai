# Jarvis for Galaxy Watch4 LTE — capability map

**Product target:** Galaxy Watch4 LTE, running its stock Wear OS / Wear OS Powered by Samsung software. This is an app project, not a replacement operating system.

## Product direction

Make the Jarvis app aware of every capability exposed by this specific watch and its software version. Use a runtime capability check instead of assuming every sensor exists. Features that read personal data or use a battery-intensive sensor are visible, individually permissioned, and disabled until the user starts them. “Support all capabilities” does not mean silently sample or upload all data all the time.

The Watch4 LTE can make network requests directly when Wi-Fi or cellular data is available, so Jarvis does not need a paired phone for its core chat request. Samsung says Watch4 and later are not compatible with iOS; the app is therefore standalone, with server URL/passcode provisioned directly on the watch for this first version. See Samsung's [phone compatibility guide](https://www.samsung.com/us/support/answer/ANS10004668/) and Android's [Wear OS network guide](https://developer.android.com/training/wearables/data/network-communication).

## Capability inventory

| Capability family | Watch app support plan | Notes / access conditions |
|---|---|---|
| LTE / Wi-Fi / internet | Direct HTTPS to Jarvis host; show connection path and network failure state | LTE data plan must be activated with carrier. Android manages switching between Bluetooth-proxied phone network, Wi-Fi, and cellular. Metered-LTE calls should be user initiated. |
| Jarvis chat | Short text and speech turns over `/api/v1/session/start` and `/api/v1/command` | Requires server URL and Jarvis passcode. Never put model-provider API keys on the watch. |
| Microphone / voice | Foreground push-to-talk, transcript, send/cancel, spoken response later | V1 uses the system speech recognizer. Direct audio capture and streaming can be a later milestone after battery, privacy, and backend work. |
| Accelerometer / motion | Enumerate all standard sensors; measure on demand; later map movement to opt-in activity features | Prefer Health Services or Samsung's health service over rolling our own exercise algorithms. |
| Gyroscope / rotation | Capability card and on-demand readings | Don't collect raw streams unless a user starts a feature that needs them. |
| Magnetometer / compass | Capability card and on-demand heading | Requires calibration; don't promise compass accuracy indoors or near magnetic interference. |
| Barometer / pressure / elevation | Capability card; use Health Services for elevation totals where available | Don't derive health conclusions. |
| Ambient light / proximity / temperature sensors | List only when exposed by the watch API; feature-gate each one | Not every sensor has a meaningful or public read path for third-party apps. |
| Step counter / step detector / activity | Use Health Services and runtime capability checks | Passive sampling has batched delivery; do not expect fixed update timing. |
| Heart rate / IBI / PPG | Measure on demand first; opt-in active exercise later | Requires runtime health permissions. Raw PPG is sensitive and unnecessary for routine chat. |
| SpO₂ | On-demand only, where tracker is supported | Capability and Health Sensor Service version vary. Wellness display only; not diagnosis. |
| ECG | Explicit user-started measurement flow only, if SDK permits | Samsung Health Sensor SDK requires developer mode while debugging and partner registration/signature approval for public distribution. It is not a generic Android sensor. |
| BIA / body composition | Explicit user-started measurement flow only, if SDK permits | Same Samsung SDK policy. Requires a guided physical measurement; never run in background. |
| EDA / skin temperature / MF-BIA / sweat loss | Discover and show availability; implement only if the Watch4 firmware advertises it | Samsung's support matrix is model/software-dependent; some are limited to later watch generations. |
| GPS / location | A user-started location feature with a clear foreground indicator | Ask location permission only when used. Do not continuously track location by default. |
| Speaker / headphones / audio route | Spoken Jarvis reply with stop control and Bluetooth route awareness | Keep speech short; watch speaker/headphone routing and LTE battery impact matter. |
| Haptics | Confirmations, errors, and subtle state changes | Haptics are a user setting and should be quiet by default. |
| Crown / side buttons / touch / rotary input | Use system input behavior and watch-sized navigation | Don't override system gestures or long-press behavior. |
| Display / ambient mode / always-on | High-contrast glanceable responses and compact status | Avoid continuously animated backgrounds; keep the display and GPU budget low. |
| Tiles / complications / notifications | Later quick status, voice shortcut, and actionable notifications | Add after core app stability; show only data the user has chosen to expose at a glance. |
| Health Services / exercise | Later foreground workout session with explicit start/stop | Wear OS Health Services provides platform-optimized exercise and health metrics. Don't duplicate its aggregation. |
| Samsung Health Sensor Service | Planned adapter for Watch4-specific trackers | SDK is a Samsung AAR with partner policies. Check tracker availability at runtime and show `unsupported`, `permission needed`, or `partner access needed` distinctly. |

## Rollout

### W0 — Build and install path

- Install Android SDK / Platform Tools and a supported JDK on the Mac.
- Enable Developer options and ADB debugging on the watch; connect ADB over Wi-Fi. Samsung's instructions require the watch and Mac to be on the same Wi-Fi network and the user to approve the ADB key on the watch.
- Confirm model, Wear OS version, SDK level, and actual sensor inventory from the device before promising support.

### W1 — Standalone Jarvis shell (current source scaffold)

- App is standalone and connects directly to the configured HTTPS Jarvis server.
- Set server URL and passcode on watch; store passcode encrypted with an Android Keystore AES-GCM key.
- Short voice-to-text turn and typed fallback; show returned text and explicit network/auth errors.
- Discover all `SensorManager` standard sensors at runtime. Allow one-shot foreground measurement and stop immediately after a result or app pause.

### W2 — Platform health and Samsung adapter

- Add Health Services for standard metrics (heart rate spot reads, steps, exercise metrics) with consent and battery-aware collection.
- Obtain and integrate Samsung Health Sensor SDK AAR; use capability checks for each `HealthTrackerType`.
- Add ECG/BIA/SpO₂/PPG and other SDK-supported flows only when the target watch reports support and policy allows access.
- Complete Samsung partner registration before any public distribution that depends on the Samsung SDK.

### W3 — Watch-native surfaces and polished voice

- Replace the starter view hierarchy with Wear Compose / Wear Material components and rotary/swipe navigation.
- Add a Tile and complication with only user-selected, low-sensitivity status.
- Add short TTS response, stop speech, audio-route handling, transcript review, and interruption recovery.
- Add foreground exercise sessions, if requested, with the appropriate ongoing indicator.

### W4 — Trust and release

- Add settings export/reset, data retention controls, per-sensor permission state, and a visible sensor activity indicator.
- Review threat model, network/TLS, API passcode rotation, logs, and server-side per-watch revocation.
- Exercise LTE, Wi-Fi, no-network, low-battery, watch-off-wrist, and permission-revoked cases.
- Build signed release artifact, document Samsung SDK approval, and publish only after human review.

## Privacy and battery rules

- No background raw sensor or microphone capture in the initial release.
- Each sensitive capability has a plain-language purpose, an explicit enable/start action, visible active status, and an immediate stop.
- Send health/location values to the Jarvis server only for a request that needs them and after the user has enabled that feature. Do not add them to every prompt by default.
- Keep raw audio and raw PPG/ECG/accelerometer buffers out of logs and persistent storage.
- Use platform health aggregators for activity and health metrics; don't invent medical interpretations. Samsung states its sensor data is for fitness/wellness, not diagnosis or treatment.
- Batch or defer nonessential network activity on LTE. Never poll sensors or Jarvis in a tight loop.

## Current source scaffold and current blocker

`android/wear` contains a standalone starter: direct HTTPS Jarvis requests, encrypted passcode storage, voice-recognizer handoff, and a runtime standard-sensor catalog with one-shot reads. The Samsung health tracker SDK, Health Services integration, polished Wear Compose UI, tiles, and full sensor feature flows remain follow-up work.

The current Mac session has Xcode but no Android Studio, Android SDK/ADB, Gradle, or usable JDK. The source has not been built or installed yet. Before installing, set up the Android toolchain, enable Watch Developer options and ADB debugging, connect over Wi-Fi, and approve the Mac's ADB key on the watch.

References: [Wear OS app creation](https://developer.android.com/training/wearables/get-started/creating), [Wear OS standalone/network apps](https://developer.android.com/training/wearables/data/network-communication), [Health Services](https://developer.android.com/health-and-fitness/health-services), [Samsung Health Sensor SDK](https://developer.samsung.com/health/sensor/overview.html), [Samsung SDK policy and developer mode](https://developer.samsung.com/health/sensor/guide/developer-mode.html), and [Samsung ADB setup](https://developer.samsung.com/health/sensor/guide/device-settings.html).
