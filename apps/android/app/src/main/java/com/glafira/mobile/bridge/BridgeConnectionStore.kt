package com.glafira.mobile.bridge

import android.content.Context
import java.net.URI
import com.glafira.mobile.sync.DeviceApprovalStore
import com.glafira.mobile.sync.OutboxSyncScheduler

data class BridgeConnection(
    val bridgeUrl: String,
    val certificateSha256: String,
    val deviceId: String,
)

/**
 * Stores only non-secret pairing metadata. Device session bearer tokens are
 * deliberately not part of this store and remain in memory only.
 */
interface BridgeConnectionProvider {
    fun load(): BridgeConnection?

    /** Holds pairing identity stable for the duration of an authenticated request. */
    fun <T> withCurrentConnection(expected: BridgeConnection, action: () -> T): T {
        if (load() != expected) {
            throw BridgeHttpException(409, "Bridge pairing changed; refusing a stale session")
        }
        return action()
    }
}

class BridgeConnectionStore(context: Context) : BridgeConnectionProvider {
    private val appContext = context.applicationContext
    private val preferences = appContext.getSharedPreferences(
        PREFERENCES,
        Context.MODE_PRIVATE,
    )

    fun save(payload: PairingQrPayload, deviceId: String) = synchronized(processLock) {
        require(DEVICE_ID_PATTERN.matches(deviceId)) { "Bridge device identifier is invalid" }
        validateBridgeUrl(payload.bridgeUrl)
        BridgeTlsPinning.parseSha256Fingerprint(payload.certificateSha256)
        OutboxSyncScheduler.cancel(appContext)
        DeviceApprovalStore(appContext).clear()
        check(
            preferences.edit()
                .putString(BRIDGE_URL, payload.bridgeUrl)
                .putString(CERTIFICATE_PIN, payload.certificateSha256)
                .putString(DEVICE_ID, deviceId)
                .commit()
        ) { "Unable to save Bridge connection metadata" }
    }

    override fun load(): BridgeConnection? = synchronized(processLock) {
        val url = preferences.getString(BRIDGE_URL, null) ?: return@synchronized null
        val pin = preferences.getString(CERTIFICATE_PIN, null)
            ?: throw IllegalStateException("Saved Bridge certificate pin is missing")
        val deviceId = preferences.getString(DEVICE_ID, null)
            ?: throw IllegalStateException("Saved Bridge device identifier is missing")
        validateBridgeUrl(url)
        BridgeTlsPinning.parseSha256Fingerprint(pin)
        require(DEVICE_ID_PATTERN.matches(deviceId)) { "Saved Bridge device identifier is invalid" }
        BridgeConnection(url, pin, deviceId)
    }

    override fun <T> withCurrentConnection(expected: BridgeConnection, action: () -> T): T =
        synchronized(processLock) {
            if (load() != expected) {
                throw BridgeHttpException(409, "Bridge pairing changed; refusing a stale session")
            }
            action()
        }

    fun clear() = synchronized(processLock) {
        OutboxSyncScheduler.cancel(appContext)
        DeviceApprovalStore(appContext).clear()
        check(preferences.edit().clear().commit()) { "Unable to clear Bridge connection metadata" }
    }

    private fun validateBridgeUrl(value: String) {
        val uri = URI(value)
        require(uri.scheme.equals("https", ignoreCase = true)) { "Bridge URL must use HTTPS" }
        require(!uri.host.isNullOrBlank() && uri.port in 1..65535) {
            "Bridge URL must contain a host and explicit port"
        }
        require(uri.rawUserInfo == null && uri.rawQuery == null && uri.rawFragment == null) {
            "Bridge URL must not contain credentials, query or fragment"
        }
        require(uri.rawPath.isNullOrEmpty() || uri.rawPath == "/") {
            "Bridge URL must not contain a path"
        }
    }

    companion object {
        private const val PREFERENCES = "glafira_bridge_connection"
        private const val BRIDGE_URL = "bridge_url"
        private const val CERTIFICATE_PIN = "certificate_sha256"
        private const val DEVICE_ID = "device_id"
        private val processLock = Any()
        private val DEVICE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{20,64}$")
    }
}
