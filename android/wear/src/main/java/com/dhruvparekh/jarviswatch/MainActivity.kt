package com.dhruvparekh.jarviswatch

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.location.Location
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.VibrationEffect
import android.os.Vibrator
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.util.Locale
import java.util.concurrent.Executors

class MainActivity : Activity(), SensorEventListener {
    private val worker = Executors.newSingleThreadExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())
    private lateinit var store: WatchSecretStore
    private lateinit var mainScrollView: ScrollView

    private lateinit var promptField: EditText
    private lateinit var replyView: TextView
    private lateinit var statusView: TextView
    private lateinit var syncStatusView: TextView
    private lateinit var sensorList: LinearLayout
    private lateinit var sensorManager: SensorManager
    private lateinit var locationManager: LocationManager

    private var activeSensor: Sensor? = null
    private var measureButton: Button? = null
    private var textToSpeech: TextToSpeech? = null
    private var sensorTimeout: Runnable? = null

    private var isSpeaking = false
    private var lastPrompt: String = ""
    private var stopSpeechButton: Button? = null
    private var speakReplyButton: Button? = null
    private var retryButton: Button? = null

    // Latest readings for 30m telemetry
    private var lastHeartRate: Float? = null
    private var lastStepCount: Float? = null
    private var lastLatitude: Double? = null
    private var lastLongitude: Double? = null
    private var lastLocationAccuracy: Float? = null
    private var lastSyncTimeMs: Long = 0

    enum class ScreenSection { CHAT, DEVICE }
    private var activeSection = ScreenSection.CHAT

    private lateinit var chatTabBtn: Button
    private lateinit var deviceTabBtn: Button

    private lateinit var chatSection: LinearLayout
    private lateinit var deviceSection: LinearLayout

    private val speechResult = 701
    private val startupPermissionsCode = 901
    private val telemetryIntervalMs = 60 * 60 * 1000L // 1 hour

    private val telemetryRunnable = object : Runnable {
        override fun run() {
            postTelemetryAsync("scheduled_1h")
            mainHandler.postDelayed(this, telemetryIntervalMs)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        store = WatchSecretStore(this)
        sensorManager = getSystemService(SENSOR_SERVICE) as SensorManager
        locationManager = getSystemService(LOCATION_SERVICE) as LocationManager

        initTextToSpeech()
        buildScreen()
        renderSensorCatalog()
        requestAllPermissionsAtStart()

        // Post telemetry immediately once now, then schedule persistent 30m background sync
        postTelemetryAsync("now")
        TelemetrySync.schedule(this)
        mainHandler.postDelayed(telemetryRunnable, telemetryIntervalMs)
    }

    private fun requestAllPermissionsAtStart() {
        val permissions = arrayOf(
            Manifest.permission.RECORD_AUDIO,
            Manifest.permission.BODY_SENSORS,
            Manifest.permission.ACTIVITY_RECOGNITION,
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION
        )
        val missing = permissions.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isNotEmpty()) {
            requestPermissions(missing.toTypedArray(), startupPermissionsCode)
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == startupPermissionsCode) {
            statusView.text = "Connected · Ready to chat"
            readLocationSilently()
        }
    }

    private fun initTextToSpeech() {
        textToSpeech = TextToSpeech(this) { result ->
            if (result == TextToSpeech.SUCCESS) {
                textToSpeech?.language = Locale.getDefault()
                textToSpeech?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {
                        runOnUiThread {
                            isSpeaking = true
                            updatePlaybackState()
                        }
                    }
                    override fun onDone(utteranceId: String?) {
                        runOnUiThread {
                            isSpeaking = false
                            updatePlaybackState()
                        }
                    }
                    override fun onError(utteranceId: String?) {
                        runOnUiThread {
                            isSpeaking = false
                            updatePlaybackState()
                        }
                    }
                })
            }
        }
    }

    private fun buildScreen() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(16, 20, 16, 32)
        }
        val scroll = ScrollView(this).also { mainScrollView = it }
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
        }
        scroll.addView(content)

        // Header and live status badge
        content.addView(label("JARVIS", 18f).apply {
            setTextColor(0xFFFFFFFF.toInt())
            setTypeface(typeface, android.graphics.Typeface.BOLD)
        })
        statusView = label("Connected · Ready to chat", 11f).apply {
            setTextColor(0xFF81D4FA.toInt())
        }
        content.addView(statusView)

        // Navigation Tabs (Chat vs Device)
        val tabRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(0, 6, 0, 10)
        }
        chatTabBtn = tabButton("💬 Chat") { selectSection(ScreenSection.CHAT) }
        deviceTabBtn = tabButton("⌚ Device & Sync") { selectSection(ScreenSection.DEVICE) }
        tabRow.addView(chatTabBtn)
        tabRow.addView(deviceTabBtn)
        content.addView(tabRow)

        // ================= SECTION 1: CHAT =================
        chatSection = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
        }

        // Primary Voice Dictation Button
        val dictateBtn = button("🎤 Dictate message") { startSpeechInput() }.apply {
            textSize = 13f
            setBackgroundColor(0xFF1565C0.toInt())
            setTextColor(0xFFFFFFFF.toInt())
            setPadding(16, 12, 16, 12)
        }
        chatSection.addView(dictateBtn)

        // Message input / review box (editable for typed fallback)
        promptField = input("Dictate or type message…").apply {
            setBackgroundColor(0x22FFFFFF)
            setPadding(10, 10, 10, 10)
        }
        chatSection.addView(promptField)

        // Send & Clear Buttons
        val actionRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(0, 4, 0, 4)
        }
        val sendBtn = button("✈️ Send") { sendPrompt(promptField.text.toString()) }.apply {
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.2f).apply {
                setMargins(2, 0, 2, 0)
            }
            setBackgroundColor(0xFF2E7D32.toInt())
            setTextColor(0xFFFFFFFF.toInt())
        }
        val clearBtn = button("✕ Clear") {
            promptField.text.clear()
            retryButton?.visibility = View.GONE
            statusView.text = "Ready to chat."
        }.apply {
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(2, 0, 2, 0)
            }
            setBackgroundColor(0xFF37474F.toInt())
            setTextColor(0xFFECEFF1.toInt())
        }
        actionRow.addView(sendBtn)
        actionRow.addView(clearBtn)
        chatSection.addView(actionRow)

        // One-tap Retry Button
        retryButton = button("🔄 Retry last message") { retryPrompt() }.apply {
            visibility = View.GONE
            setBackgroundColor(0xFFD84315.toInt())
            setTextColor(0xFFFFFFFF.toInt())
        }
        chatSection.addView(retryButton)

        // Reply Card
        replyView = label("Your reply will appear here.", 12f).apply {
            setBackgroundColor(0x26FFFFFF)
            setTextColor(0xFFECEFF1.toInt())
            setPadding(12, 12, 12, 12)
        }
        chatSection.addView(replyView)

        // Speech Playback Row
        val playbackRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(0, 6, 0, 14)
        }
        stopSpeechButton = button("⏹️ Stop") { stopSpeech() }.apply {
            visibility = View.GONE
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(2, 0, 2, 0)
            }
            setBackgroundColor(0xFFC62828.toInt())
            setTextColor(0xFFFFFFFF.toInt())
        }
        speakReplyButton = button("🔊 Hear reply") {
            val text = replyView.text.toString()
            if (text.isNotBlank() && text != "Your reply will appear here.") {
                speakReply(text)
            }
        }.apply {
            layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
                setMargins(2, 0, 2, 0)
            }
            setBackgroundColor(0xFF455A64.toInt())
            setTextColor(0xFFFFFFFF.toInt())
        }
        playbackRow.addView(stopSpeechButton)
        playbackRow.addView(speakReplyButton)
        chatSection.addView(playbackRow)

        content.addView(chatSection)

        // ================= SECTION 2: DEVICE & TELEMETRY =================
        deviceSection = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            visibility = View.GONE
        }

        // Telemetry Card
        val telemetryCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(0x1EFFFFFF)
            setPadding(12, 10, 12, 10)
        }
        telemetryCard.addView(label("SERVER TELEMETRY (1h)", 11f).apply {
            setTextColor(0xFF90CAF9.toInt())
        })
        syncStatusView = label("Scheduled: every 1h", 10f).apply {
            setTextColor(0xFFB0BEC5.toInt())
        }
        telemetryCard.addView(syncStatusView)
        telemetryCard.addView(button("🔄 Sync to server now") {
            postTelemetryAsync("manual_tap")
        }.apply {
            setBackgroundColor(0xFF0277BD.toInt())
            setTextColor(0xFFFFFFFF.toInt())
        })
        deviceSection.addView(telemetryCard)

        // Device Diagnostics
        deviceSection.addView(button("🔋 Battery & network") { refreshDeviceStatus() })
        deviceSection.addView(button("📍 Read location once") { requestLocation() })
        deviceSection.addView(button("📳 Test haptic") { haptic() })
        deviceSection.addView(label(
            "Hardware sensors reported by this watch. Tap Measure to test one reading.",
            10f
        ).apply { setTextColor(0xFF90A4AE.toInt()) })

        sensorList = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        deviceSection.addView(sensorList)

        content.addView(deviceSection)

        root.addView(scroll, LinearLayout.LayoutParams(-1, -1))
        setContentView(root)

        selectSection(ScreenSection.CHAT)
    }

    private fun tabButton(title: String, action: () -> Unit) = Button(this).apply {
        text = title
        textSize = 10f
        setPadding(6, 6, 6, 6)
        layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            setMargins(3, 0, 3, 0)
        }
        setOnClickListener { action() }
    }

    private fun selectSection(section: ScreenSection) {
        activeSection = section
        chatSection.visibility = if (section == ScreenSection.CHAT) View.VISIBLE else View.GONE
        deviceSection.visibility = if (section == ScreenSection.DEVICE) View.VISIBLE else View.GONE

        val activeBg = 0xFF1565C0.toInt()
        val inactiveBg = 0xFF263238.toInt()
        val activeFg = 0xFFFFFFFF.toInt()
        val inactiveFg = 0xFF90A4AE.toInt()

        chatTabBtn.setBackgroundColor(if (section == ScreenSection.CHAT) activeBg else inactiveBg)
        chatTabBtn.setTextColor(if (section == ScreenSection.CHAT) activeFg else inactiveFg)

        deviceTabBtn.setBackgroundColor(if (section == ScreenSection.DEVICE) activeBg else inactiveBg)
        deviceTabBtn.setTextColor(if (section == ScreenSection.DEVICE) activeFg else inactiveFg)
    }

    private fun hideKeyboard() {
        val imm = getSystemService(INPUT_METHOD_SERVICE) as? InputMethodManager
        val view = currentFocus ?: promptField
        imm?.hideSoftInputFromWindow(view.windowToken, 0)
    }

    private fun startSpeechInput() {
        stopSpeech()
        hideKeyboard()
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.getDefault())
            putExtra(RecognizerIntent.EXTRA_PROMPT, "Ask Jarvis")
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
        }
        try {
            startActivityForResult(intent, speechResult)
        } catch (_: Exception) {
            statusView.text = "Voice recognition is not available; type below."
        }
    }

    @Deprecated("Uses system voice recognition activity for broad Wear OS compatibility")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == speechResult) {
            if (resultCode == RESULT_OK) {
                val transcript = data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
                if (!transcript.isNullOrBlank()) {
                    promptField.setText(transcript)
                    lastPrompt = transcript
                    retryButton?.visibility = View.GONE
                    statusView.text = "Message ready. Tap Send."
                    mainScrollView.post { mainScrollView.smoothScrollTo(0, promptField.top) }
                } else {
                    statusView.text = "No speech detected. Try again or type."
                }
            } else if (resultCode == RESULT_CANCELED) {
                statusView.text = "Voice dictation cancelled."
            }
        }
    }

    private fun sendPrompt(prompt: String) {
        val clean = prompt.trim()
        if (clean.isBlank()) {
            statusView.text = "Speak or type a question first."
            return
        }
        stopSpeech()
        lastPrompt = clean
        promptField.text.clear()
        hideKeyboard()
        retryButton?.visibility = View.GONE
        statusView.text = "Thinking…"
        mainScrollView.post { mainScrollView.smoothScrollTo(0, replyView.top) }
        worker.execute {
            val result = runCatching { JarvisApi(store).ask(clean) }
            runOnUiThread {
                result.fold(
                    { response ->
                        replyView.text = response
                        statusView.text = "Jarvis replied"
                        speakReply(response)
                        mainScrollView.post { mainScrollView.smoothScrollTo(0, replyView.top) }
                    },
                    { error ->
                        statusView.text = error.message ?: "Couldn't reach Jarvis"
                        retryButton?.visibility = View.VISIBLE
                    }
                )
            }
        }
    }

    private fun retryPrompt() {
        val prompt = promptField.text.toString().ifBlank { lastPrompt }
        if (prompt.isNotBlank()) {
            sendPrompt(prompt)
        } else {
            statusView.text = "No previous message to retry."
        }
    }

    private fun cleanForTts(raw: String): String {
        return raw
            .replace(Regex("[*#`_~>]"), "")
            .replace(Regex("\\[([^\\]]+)\\]\\([^\\)]+\\)"), "$1")
            .trim()
    }

    private fun speakReply(text: String) {
        if (text.isBlank() || text == "Your reply will appear here.") return
        val tts = textToSpeech ?: return
        tts.stop()
        val spoken = cleanForTts(text)
        val params = Bundle().apply {
            putString(TextToSpeech.Engine.KEY_PARAM_UTTERANCE_ID, "jarvis-reply-" + System.currentTimeMillis())
        }
        tts.speak(spoken, TextToSpeech.QUEUE_FLUSH, params, "jarvis-reply")
        isSpeaking = true
        updatePlaybackState()
    }

    private fun stopSpeech() {
        textToSpeech?.stop()
        isSpeaking = false
        updatePlaybackState()
    }

    private fun updatePlaybackState() {
        stopSpeechButton?.visibility = if (isSpeaking) View.VISIBLE else View.GONE
        speakReplyButton?.text = if (isSpeaking) "Speaking…" else "🔊 Hear reply"
    }

    private fun collectMetrics(): Map<String, Any> {
        val metrics = mutableMapOf<String, Any>()
        val battery = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = battery?.getIntExtra("level", -1) ?: -1
        val scale = battery?.getIntExtra("scale", -1) ?: -1
        val status = battery?.getIntExtra("status", -1) ?: -1
        val isCharging = status == android.os.BatteryManager.BATTERY_STATUS_CHARGING ||
                status == android.os.BatteryManager.BATTERY_STATUS_FULL
        val percent = if (level >= 0 && scale > 0) level * 100 / scale else -1
        metrics["battery_percent"] = percent
        metrics["battery_charging"] = isCharging

        runCatching {
            val connectivity = getSystemService(CONNECTIVITY_SERVICE) as ConnectivityManager
            val active = connectivity.activeNetwork
            val capabilities = active?.let(connectivity::getNetworkCapabilities)
            val netType = when {
                capabilities == null -> "offline"
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "cellular"
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_BLUETOOTH) -> "Bluetooth-proxied"
                else -> "connected"
            }
            val hasInternet = capabilities?.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) == true
            metrics["network_transport"] = netType
            metrics["has_internet"] = hasInternet
        }

        lastHeartRate?.let { metrics["heart_rate_bpm"] = it }
        lastStepCount?.let { metrics["steps"] = it }
        lastLatitude?.let { metrics["latitude"] = it }
        lastLongitude?.let { metrics["longitude"] = it }
        lastLocationAccuracy?.let { metrics["location_accuracy_m"] = it }
        metrics["device_time"] = System.currentTimeMillis()
        return metrics
    }

    private fun postTelemetryAsync(trigger: String) {
        worker.execute {
            val metrics = collectMetrics()
            val result = runCatching { JarvisApi(store).checkin(metrics) }
            runOnUiThread {
                result.fold(
                    {
                        lastSyncTimeMs = System.currentTimeMillis()
                        val timeStr = java.text.SimpleDateFormat("HH:mm", Locale.getDefault())
                            .format(java.util.Date(lastSyncTimeMs))
                        syncStatusView.text = "Synced to server at $timeStr ($trigger)"
                    },
                    { error ->
                        val msg = error.message?.take(35) ?: "Network error"
                        syncStatusView.text = "Sync pending: $msg"
                    }
                )
            }
        }
    }

    private fun readLocationSilently() {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) return
        val provider = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .firstOrNull { runCatching { locationManager.isProviderEnabled(it) }.getOrDefault(false) } ?: return
        locationManager.getCurrentLocation(provider, null, mainExecutor) { location: Location? ->
            if (location != null) {
                lastLatitude = location.latitude
                lastLongitude = location.longitude
                lastLocationAccuracy = location.accuracy
            }
        }
    }

    private fun requestLocation() {
        if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION), startupPermissionsCode)
            return
        }
        val provider = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .firstOrNull { runCatching { locationManager.isProviderEnabled(it) }.getOrDefault(false) }
        if (provider == null) {
            statusView.text = "Location unavailable. Turn on watch location."
            return
        }
        statusView.text = "Reading location once…"
        locationManager.getCurrentLocation(provider, null, mainExecutor) { location: Location? ->
            if (location != null) {
                lastLatitude = location.latitude
                lastLongitude = location.longitude
                lastLocationAccuracy = location.accuracy
                statusView.text = "Location: %.4f, %.4f ±%dm".format(
                    Locale.US, location.latitude, location.longitude, location.accuracy.toInt()
                )
            } else {
                statusView.text = "No location fix. Try outdoors."
            }
        }
    }

    private fun refreshDeviceStatus() {
        val battery = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = battery?.getIntExtra("level", -1) ?: -1
        val scale = battery?.getIntExtra("scale", -1) ?: -1
        val percent = if (level >= 0 && scale > 0) level * 100 / scale else -1
        val (network, internet) = runCatching {
            val connectivity = getSystemService(CONNECTIVITY_SERVICE) as ConnectivityManager
            val active = connectivity.activeNetwork
            val capabilities = active?.let(connectivity::getNetworkCapabilities)
            val net = when {
                capabilities == null -> "offline"
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "cellular"
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_BLUETOOTH) -> "Bluetooth-proxied"
                else -> "connected"
            }
            val hasInternet = capabilities?.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) == true
            Pair(net, hasInternet)
        }.getOrDefault(Pair("network unknown", false))

        statusView.text = "Battery ${if (percent >= 0) "$percent%" else "unknown"} · $network ${if (internet) "with internet" else "no internet"}"
    }

    private fun haptic() {
        val vibrator = getSystemService(VIBRATOR_SERVICE) as? Vibrator
        if (vibrator?.hasVibrator() == true) {
            vibrator.vibrate(VibrationEffect.createOneShot(45, VibrationEffect.DEFAULT_AMPLITUDE))
            statusView.text = "Haptic feedback is available"
        } else {
            statusView.text = "Haptics not available"
        }
    }

    private fun renderSensorCatalog() {
        sensorList.removeAllViews()
        val sensors = sensorManager.getSensorList(Sensor.TYPE_ALL)
            .sortedWith(compareBy({ sensorGroup(it.type) }, { it.name }))
        if (sensors.isEmpty()) {
            sensorList.addView(label("No standard sensors reported.", 11f))
            return
        }
        sensors.forEach { sensor ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(0, 6, 0, 6)
            }
            row.addView(label(sensor.name, 12f))
            row.addView(label("${sensorGroup(sensor.type)} · ${sensor.vendor}", 10f).apply {
                setTextColor(0xFF90A4AE.toInt())
            })
            val button = button("Measure") { measureOnce(sensor) }
            row.addView(button)
            sensorList.addView(row)
        }
    }

    private fun measureOnce(sensor: Sensor) {
        stopSensor()
        activeSensor = sensor
        measureButton?.text = "Measure"
        val button = sensorList.findButtonForSensor(sensor.name)
        measureButton = button
        button?.text = "Reading…"

        val registered = sensorManager.registerListener(this, sensor, SensorManager.SENSOR_DELAY_NORMAL)
        if (!registered) {
            button?.text = "Unavailable"
            statusView.text = "Sensor unavailable to regular apps"
        } else {
            statusView.text = "Reading ${sensor.name}…"
            val timeout = Runnable {
                if (activeSensor == sensor) {
                    stopSensor()
                    statusView.text = "No reading arrived. Try wearing watch."
                }
            }
            sensorTimeout = timeout
            mainHandler.postDelayed(timeout, 8_000)
        }
    }

    override fun onSensorChanged(event: SensorEvent) {
        val values = event.values.take(4).joinToString { "%.2f".format(Locale.US, it) }
        statusView.text = "${event.sensor.name}: $values"
        when (event.sensor.type) {
            Sensor.TYPE_HEART_RATE -> lastHeartRate = event.values.firstOrNull()
            Sensor.TYPE_STEP_COUNTER -> lastStepCount = event.values.firstOrNull()
        }
        measureButton?.text = "Measure"
        stopSensor()
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit

    private fun stopSensor() {
        if (::sensorManager.isInitialized) sensorManager.unregisterListener(this)
        sensorTimeout?.let(mainHandler::removeCallbacks)
        sensorTimeout = null
        measureButton?.text = "Measure"
        measureButton = null
        activeSensor = null
    }

    private fun sensorGroup(type: Int): String = when (type) {
        Sensor.TYPE_ACCELEROMETER -> "Motion · acceleration"
        Sensor.TYPE_GYROSCOPE -> "Motion · rotation"
        Sensor.TYPE_MAGNETIC_FIELD -> "Direction · magnetic field"
        Sensor.TYPE_PRESSURE -> "Environment · barometer"
        Sensor.TYPE_LIGHT -> "Environment · light"
        Sensor.TYPE_PROXIMITY -> "Proximity"
        Sensor.TYPE_HEART_RATE -> "Health · heart rate"
        Sensor.TYPE_STEP_COUNTER -> "Activity · steps"
        Sensor.TYPE_STEP_DETECTOR -> "Activity · step event"
        Sensor.TYPE_GRAVITY -> "Motion · gravity"
        Sensor.TYPE_LINEAR_ACCELERATION -> "Motion · linear acceleration"
        Sensor.TYPE_ROTATION_VECTOR -> "Orientation"
        Sensor.TYPE_GAME_ROTATION_VECTOR -> "Orientation · relative"
        Sensor.TYPE_AMBIENT_TEMPERATURE -> "Environment · temperature"
        else -> "Sensor type $type"
    }

    private fun label(text: String, size: Float) = TextView(this).apply {
        this.text = text
        textSize = size
        gravity = Gravity.CENTER
        setPadding(4, 6, 4, 6)
    }

    private fun input(hintText: String) = EditText(this).apply {
        hint = hintText
        textSize = 13f
        isSingleLine = true
        imeOptions = EditorInfo.IME_ACTION_SEND
        setPadding(8, 8, 8, 8)
        setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_SEND || actionId == EditorInfo.IME_ACTION_DONE) {
                sendPrompt(text.toString())
                true
            } else false
        }
    }

    private fun button(title: String, action: () -> Unit) = Button(this).apply {
        text = title
        textSize = 12f
        setOnClickListener { action() }
    }

    override fun onPause() {
        stopSensor()
        // Do not call stopSpeech() on brief pause so speech doesn't die if screen dims or user pulls quick settings
        super.onPause()
    }

    override fun onDestroy() {
        mainHandler.removeCallbacks(telemetryRunnable)
        worker.shutdownNow()
        stopSpeech()
        textToSpeech?.shutdown()
        super.onDestroy()
    }
}

private fun LinearLayout.findButtonForSensor(sensorName: String): Button? {
    for (i in 0 until childCount) {
        val row = getChildAt(i) as? LinearLayout ?: continue
        val name = row.getChildAt(0) as? TextView
        if (name?.text == sensorName) {
            for (j in 0 until row.childCount) if (row.getChildAt(j) is Button) return row.getChildAt(j) as Button
        }
    }
    return null
}
