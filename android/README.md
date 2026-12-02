# Jarvis Watch app

Standalone Wear OS app for Galaxy Watch4 LTE. It talks directly to the configured Jarvis HTTPS server, so its basic chat path does not depend on the iPhone or a paired Android phone. It is a companion application, not a custom watch OS.

## Current starter features

- Enter the Jarvis server URL and passcode on the watch.
- Store the passcode encrypted with an Android Keystore AES-GCM key.
- Test the connection, create a Jarvis session, and send short chat requests.
- Use Wear OS/system speech recognition to dictate a question, with typed input fallback.
- Read a Jarvis reply aloud with system text-to-speech; stop playback on demand.
- Discover every standard sensor the device reports through `SensorManager`; request one foreground reading at a time and stop on pause.
- Read battery/network state on demand, provide haptic feedback, and read location once only after a user action and permission.

The Samsung Health Sensor SDK and Health Services are not integrated yet. ECG, BIA, SpO₂, PPG, and other health tracker paths need runtime capability checks, permissions, device validation, and Samsung SDK policy setup. See [the capability map](../docs/WATCH4-JARVIS-CAPABILITY-MAP.md).

## Mac setup and install

This repo's current Mac environment does not have Android Studio, Android SDK/ADB, Gradle, or a usable Java runtime. Install Android Studio (which supplies a supported JDK and SDK Manager) or install a supported JDK plus Android SDK command-line tools. Open this `android` directory as a project in Android Studio and let it install the required SDK/build tools.

On the watch:

1. Connect the LTE plan and make sure the watch can load a normal HTTPS page independently when away from the phone.
2. Join the watch and Mac to the same Wi-Fi network for developer install; ADB debugging is separate from LTE internet access.
3. Open **Settings → About watch → Software version** and tap it five times to show Developer options.
4. In **Settings → Developer options**, enable **ADB debugging** and **Debug over Wi-Fi**. Samsung notes menu names vary by software version.
5. Use the displayed watch IP/port to connect from Android Studio's Device Manager or `adb connect <watch-ip>:<port>`. Accept the debugging key on the watch.
6. Select the `wear` run configuration / app module and install. Enter the HTTPS Jarvis URL and passcode directly on the watch.

Samsung's [Galaxy Watch debugging guide](https://developer.samsung.com/health/sensor/guide/device-settings.html) has the current device steps. The watch cannot be paired with an iPhone; it uses standalone LTE/Wi-Fi for this app unless an Android phone is later used.

## Server

Set the server field to the public Jarvis HTTPS base URL, including `/jarvis` when that is the configured app path, for example `https://<your-host>/jarvis`. The app appends `/api/v1/...` paths. Never enter a model-provider API key here; the watch only needs the Jarvis app passcode.
