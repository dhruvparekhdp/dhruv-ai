package com.dhruvparekh.jarviswatch

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class JarvisApi(private val store: WatchSecretStore) {
    fun verify() {
        val session = startSession()
        require(session.isNotBlank()) { "Jarvis didn't start a session" }
    }

    fun checkin(metrics: Map<String, Any>): String {
        val payload = JSONObject().apply {
            put("device_id", WatchConfig.DEVICE_ID)
            put("name", WatchConfig.DEVICE_NAME)
            put("platform", "wear_os")
            put("model", android.os.Build.MODEL)
            put("os_version", "Wear OS ${android.os.Build.VERSION.RELEASE} (API ${android.os.Build.VERSION.SDK_INT})")
            put("app_version", "0.1.0")
            put("via", "periodic_telemetry")
            put("metrics", JSONObject(metrics))
        }
        return request("/api/v1/devices/checkin", "POST", payload.toString())
    }

    fun ask(prompt: String): String {
        var currentSession = store.sessionId() ?: startSession().also(store::saveSessionId)
        val body = JSONObject().put("session_id", currentSession).put("prompt", prompt)
        val json = try {
            request("/api/v1/command", "POST", body.toString())
        } catch (e: Exception) {
            val msg = e.message.orEmpty()
            if (msg.contains("session") || msg.contains("404")) {
                // Session expired or invalidated on server, acquire a fresh session and retry once
                store.clearSessionId()
                currentSession = startSession().also(store::saveSessionId)
                val retryBody = JSONObject().put("session_id", currentSession).put("prompt", prompt)
                request("/api/v1/command", "POST", retryBody.toString())
            } else {
                throw e
            }
        }
        return JSONObject(json).optString("response").ifBlank { "Jarvis returned an empty response." }
    }

    private fun startSession(): String {
        val json = request("/api/v1/session/start", "POST", """{"client_type":"WEAR_OS"}""")
        val id = JSONObject(json).optString("session_id")
        require(id.isNotBlank()) { "Server did not provide a valid session ID" }
        return id
    }

    private fun request(path: String, method: String, body: String): String {
        val base = store.serverUrl()?.trimEnd('/') ?: error("Set the Jarvis server URL first")
        val secret = store.passcode() ?: error("Set the Jarvis passcode first")
        val connection = try {
            URL(base + path).openConnection() as HttpURLConnection
        } catch (e: Exception) {
            throw java.io.IOException("Invalid server URL: ${e.message}")
        }
        connection.requestMethod = method
        connection.connectTimeout = 12_000
        connection.readTimeout = 45_000
        connection.setRequestProperty("X-Jarvis-Passcode", secret)
        connection.setRequestProperty("Accept", "application/json")
        if (body.isNotEmpty()) {
            connection.doOutput = true
            connection.setRequestProperty("Content-Type", "application/json")
            connection.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
        }
        val status = try {
            connection.responseCode
        } catch (e: java.net.SocketTimeoutException) {
            connection.disconnect()
            throw java.io.IOException("Request timed out connecting to Jarvis")
        } catch (e: java.io.IOException) {
            connection.disconnect()
            throw java.io.IOException("Network error: ${e.message ?: "Could not reach Jarvis"}")
        }
        val stream = if (status in 200..299) connection.inputStream else connection.errorStream
        val text = stream?.bufferedReader()?.use { it.readText() }.orEmpty()
        connection.disconnect()
        if (status !in 200..299) {
            val detail = runCatching { JSONObject(text).optString("detail") }.getOrDefault("")
            val reason = when (status) {
                401, 403 -> "Passcode rejected by server"
                404 -> "Session not found or endpoint unavailable"
                429 -> "Rate limit reached. Please wait a moment."
                502 -> "Jarvis backend engine error"
                else -> "Server returned status $status"
            }
            error(if (detail.isBlank()) reason else "$reason: $detail")
        }
        return text
    }
}
