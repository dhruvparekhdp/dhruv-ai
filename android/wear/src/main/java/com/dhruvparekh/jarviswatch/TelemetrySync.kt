package com.dhruvparekh.jarviswatch

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.SystemClock
import java.util.concurrent.Executors

class TelemetryReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val pendingResult = goAsync()
        val trigger = when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED -> "boot_reschedule"
            TelemetrySync.ACTION_SYNC -> "alarm_1h"
            else -> intent.action ?: "alarm_1h"
        }
        TelemetrySync.syncNow(context, trigger) {
            pendingResult.finish()
        }
        TelemetrySync.schedule(context)
    }
}

object TelemetrySync {
    const val ACTION_SYNC = "com.dhruvparekh.jarviswatch.ACTION_SYNC_TELEMETRY"
    private const val INTERVAL_MS = 60 * 60 * 1000L // 1 hour
    private val executor = Executors.newSingleThreadExecutor()

    fun schedule(context: Context) {
        val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as? AlarmManager ?: return
        val intent = Intent(context, TelemetryReceiver::class.java).apply {
            action = ACTION_SYNC
        }
        val pendingIntent = PendingIntent.getBroadcast(
            context,
            1001,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val triggerAtMillis = SystemClock.elapsedRealtime() + INTERVAL_MS
        alarmManager.setAndAllowWhileIdle(
            AlarmManager.ELAPSED_REALTIME_WAKEUP,
            triggerAtMillis,
            pendingIntent
        )
    }

    fun syncNow(context: Context, trigger: String, onComplete: ((Boolean) -> Unit)? = null) {
        val appContext = context.applicationContext
        executor.execute {
            var success = false
            try {
                val metrics = collectMetrics(appContext)
                val store = WatchSecretStore(appContext)
                JarvisApi(store).checkin(metrics)
                success = true
            } catch (_: Exception) {
            } finally {
                onComplete?.invoke(success)
            }
        }
    }

    fun collectMetrics(context: Context): Map<String, Any> {
        val metrics = mutableMapOf<String, Any>()
        val battery = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = battery?.getIntExtra("level", -1) ?: -1
        val scale = battery?.getIntExtra("scale", -1) ?: -1
        val status = battery?.getIntExtra("status", -1) ?: -1
        val isCharging = status == android.os.BatteryManager.BATTERY_STATUS_CHARGING ||
                status == android.os.BatteryManager.BATTERY_STATUS_FULL
        val percent = if (level >= 0 && scale > 0) level * 100 / scale else -1
        metrics["battery_percent"] = percent
        metrics["battery_charging"] = isCharging

        runCatching {
            val connectivity = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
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

        // Try getting last known location if available
        runCatching {
            val locManager = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
            val provider = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
                .firstOrNull { runCatching { locManager.isProviderEnabled(it) }.getOrDefault(false) }
            if (provider != null) {
                locManager.getLastKnownLocation(provider)?.let { loc ->
                    metrics["latitude"] = loc.latitude
                    metrics["longitude"] = loc.longitude
                    metrics["location_accuracy_m"] = loc.accuracy
                }
            }
        }

        metrics["device_time"] = System.currentTimeMillis()
        return metrics
    }
}
