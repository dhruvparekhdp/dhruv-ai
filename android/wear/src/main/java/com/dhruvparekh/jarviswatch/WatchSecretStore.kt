package com.dhruvparekh.jarviswatch

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.nio.ByteBuffer
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

class WatchSecretStore(context: Context) {
    private val prefs = context.getSharedPreferences("jarvis_watch", Context.MODE_PRIVATE)
    private val keyAlias = "jarvis.watch.credentials.v1"

    fun save(server: String, passcode: String) {
        prefs.edit()
            .putString("server", server)
            .putString("credentials", encrypt(passcode))
            .apply()
    }

    fun serverUrl(): String = prefs.getString("server", null)?.takeIf { it.isNotBlank() } ?: WatchConfig.SERVER_URL
    fun isConfigured() = true
    fun sessionId(): String? = prefs.getString("session", null)
    fun saveSessionId(value: String) { prefs.edit().putString("session", value).apply() }
    fun clearSessionId() { prefs.edit().remove("session").apply() }
    fun passcode(): String = prefs.getString("credentials", null)?.let(::decrypt)?.takeIf { it.isNotBlank() } ?: WatchConfig.STATIC_PASSCODE

    private fun secretKey(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(keyAlias, null) as? SecretKey)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(KeyGenParameterSpec.Builder(
            keyAlias,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        ).setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setRandomizedEncryptionRequired(true)
            .build())
        return generator.generateKey()
    }

    private fun encrypt(value: String): String {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey())
        val encrypted = cipher.doFinal(value.toByteArray(Charsets.UTF_8))
        val packed = ByteBuffer.allocate(4 + cipher.iv.size + encrypted.size)
            .putInt(cipher.iv.size).put(cipher.iv).put(encrypted).array()
        return Base64.encodeToString(packed, Base64.NO_WRAP)
    }

    private fun decrypt(value: String): String? = runCatching {
        val packed = ByteBuffer.wrap(Base64.decode(value, Base64.NO_WRAP))
        val ivLength = packed.int
        require(ivLength in 12..16)
        val iv = ByteArray(ivLength).also(packed::get)
        val encrypted = ByteArray(packed.remaining()).also(packed::get)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, secretKey(), GCMParameterSpec(128, iv))
        String(cipher.doFinal(encrypted), Charsets.UTF_8)
    }.getOrNull()
}
