package com.glafira.mobile.bridge

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import java.time.Instant
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

data class StoredBridgeSession(
    val accessToken: String,
    val expiresAt: Instant,
)

/** AES-GCM ciphertext storage bound to the server-issued device ID with authenticated data. */
class BridgeSessionTokenStore(context: Context) {
    private val preferences: SharedPreferences = context.applicationContext
        .getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)

    fun save(deviceId: String, accessToken: String, expiresAt: Instant) {
        validateDeviceId(deviceId)
        require(TOKEN_PATTERN.matches(accessToken)) { "Bridge access token is invalid" }
        require(expiresAt.isAfter(Instant.now())) { "Bridge access token is already expired" }
        val plaintext = accessToken.toByteArray(StandardCharsets.UTF_8)
        try {
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
            cipher.updateAAD(deviceId.toByteArray(StandardCharsets.UTF_8))
            val ciphertext = cipher.doFinal(plaintext)
            val saved = preferences.edit()
                .putString(DEVICE_ID, deviceId)
                .putString(IV, Base64.encodeToString(cipher.iv, Base64.NO_WRAP))
                .putString(CIPHERTEXT, Base64.encodeToString(ciphertext, Base64.NO_WRAP))
                .putLong(EXPIRES_AT, expiresAt.toEpochMilli())
                .commit()
            if (!saved) throw BridgeSessionTokenStoreException.StorageFailure("Unable to persist encrypted Bridge session")
        } catch (error: BridgeSessionTokenStoreException) {
            throw error
        } catch (error: Exception) {
            throw BridgeSessionTokenStoreException.StorageFailure("Unable to protect Bridge session in Android Keystore", error)
        } finally {
            plaintext.fill(0)
        }
    }

    fun load(deviceId: String, now: Instant = Instant.now()): StoredBridgeSession? {
        validateDeviceId(deviceId)
        val storedDevice = preferences.getString(DEVICE_ID, null)
        val encodedIv = preferences.getString(IV, null)
        val encodedCiphertext = preferences.getString(CIPHERTEXT, null)
        val expiry = if (preferences.contains(EXPIRES_AT)) preferences.getLong(EXPIRES_AT, 0L) else null
        if (storedDevice == null && encodedIv == null && encodedCiphertext == null && expiry == null) return null
        if (storedDevice == null || encodedIv == null || encodedCiphertext == null || expiry == null) {
            clear()
            throw BridgeSessionTokenStoreException.Corrupt("Stored Bridge session is incomplete")
        }
        if (storedDevice != deviceId) {
            clear()
            return null
        }
        val expiresAt = Instant.ofEpochMilli(expiry)
        if (!expiresAt.isAfter(now)) {
            clear()
            return null
        }
        return try {
            val iv = Base64.decode(encodedIv, Base64.NO_WRAP)
            val ciphertext = Base64.decode(encodedCiphertext, Base64.NO_WRAP)
            require(iv.size == GCM_IV_BYTES && ciphertext.size >= GCM_TAG_BYTES) {
                "Stored Bridge session ciphertext is malformed"
            }
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.DECRYPT_MODE, loadKey(), GCMParameterSpec(GCM_TAG_BITS, iv))
            cipher.updateAAD(deviceId.toByteArray(StandardCharsets.UTF_8))
            val plaintext = cipher.doFinal(ciphertext)
            try {
                val token = String(plaintext, StandardCharsets.UTF_8)
                if (!TOKEN_PATTERN.matches(token)) {
                    throw IllegalArgumentException("Stored Bridge session token is malformed")
                }
                StoredBridgeSession(token, expiresAt)
            } finally {
                plaintext.fill(0)
            }
        } catch (error: Exception) {
            clear()
            throw BridgeSessionTokenStoreException.Corrupt(
                "Stored Bridge session cannot be authenticated; reauthentication is required",
                error,
            )
        }
    }

    fun clear() {
        if (!preferences.edit()
                .remove(DEVICE_ID)
                .remove(IV)
                .remove(CIPHERTEXT)
                .remove(EXPIRES_AT)
                .commit()
        ) {
            throw BridgeSessionTokenStoreException.StorageFailure("Unable to clear encrypted Bridge session")
        }
    }

    private fun getOrCreateKey(): SecretKey {
        val keyStore = KeyStore.getInstance(KEYSTORE_PROVIDER).apply { load(null) }
        val existing = keyStore.getKey(KEY_ALIAS, null) as? SecretKey
        if (existing != null) return existing
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, KEYSTORE_PROVIDER)
        generator.init(
            KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .setKeySize(256)
                .build(),
        )
        return generator.generateKey()
    }

    private fun loadKey(): SecretKey {
        val keyStore = KeyStore.getInstance(KEYSTORE_PROVIDER).apply { load(null) }
        return keyStore.getKey(KEY_ALIAS, null) as? SecretKey
            ?: throw IllegalStateException("Android Keystore Bridge session key is missing")
    }

    private fun validateDeviceId(deviceId: String) {
        require(DEVICE_ID_PATTERN.matches(deviceId)) { "Core device identifier is invalid" }
    }

    companion object {
        internal const val KEY_ALIAS = "glafira.bridge.session.aesgcm.v1"
        private const val KEYSTORE_PROVIDER = "AndroidKeyStore"
        private const val PREFERENCES = "glafira_bridge_session"
        private const val DEVICE_ID = "server_device_id"
        private const val IV = "access_token_iv"
        private const val CIPHERTEXT = "access_token_ciphertext"
        private const val EXPIRES_AT = "access_token_expires_at"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
        private const val GCM_IV_BYTES = 12
        private const val GCM_TAG_BITS = 128
        private const val GCM_TAG_BYTES = GCM_TAG_BITS / 8
        private val DEVICE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{20,64}$")
        private val TOKEN_PATTERN = Regex("^[A-Za-z0-9_-]{32,128}$")
    }
}

sealed class BridgeSessionTokenStoreException(message: String, cause: Throwable? = null) :
    Exception(message, cause) {
    class Corrupt(message: String, cause: Throwable? = null) : BridgeSessionTokenStoreException(message, cause)
    class StorageFailure(message: String, cause: Throwable? = null) : BridgeSessionTokenStoreException(message, cause)
}
