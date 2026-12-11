package com.glafira.mobile.bridge

import android.content.Context
import android.content.SharedPreferences
import java.net.URI
import java.net.InetAddress

data class DeviceEnrollment(
    val deviceId: String,
    val bridgeUrl: String,
    val certificateSha256: String,
)

/** Stores only the server-issued enrollment reference and the owner-pinned Bridge endpoint. */
class DeviceEnrollmentStore(context: Context) {
    private val preferences: SharedPreferences = context.applicationContext
        .getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)

    fun save(payload: PairingQrPayload, serverDeviceId: String) {
        require(DEVICE_ID_PATTERN.matches(serverDeviceId)) { "Core returned an invalid device identifier" }
        validateEndpoint(payload.bridgeUrl, payload.certificateSha256)
        val saved = preferences.edit()
            .putString(DEVICE_ID, serverDeviceId)
            .putString(BRIDGE_URL, payload.bridgeUrl)
            .putString(CERTIFICATE_SHA256, payload.certificateSha256)
            .commit()
        if (!saved) throw DeviceEnrollmentException.StorageFailure("Unable to persist the Bridge enrollment reference")
    }

    fun load(): DeviceEnrollment? {
        val deviceId = preferences.getString(DEVICE_ID, null)
        val bridgeUrl = preferences.getString(BRIDGE_URL, null)
        val fingerprint = preferences.getString(CERTIFICATE_SHA256, null)
        if (deviceId == null && bridgeUrl == null && fingerprint == null) return null
        if (deviceId == null || bridgeUrl == null || fingerprint == null) {
            clear()
            throw DeviceEnrollmentException.Corrupt("Stored Bridge enrollment is incomplete")
        }
        return try {
            require(DEVICE_ID_PATTERN.matches(deviceId))
            validateEndpoint(bridgeUrl, fingerprint)
            DeviceEnrollment(deviceId, bridgeUrl, fingerprint)
        } catch (error: Exception) {
            clear()
            throw DeviceEnrollmentException.Corrupt("Stored Bridge enrollment is invalid", error)
        }
    }

    fun clear() {
        if (!preferences.edit()
                .remove(DEVICE_ID)
                .remove(BRIDGE_URL)
                .remove(CERTIFICATE_SHA256)
                .commit()
        ) {
            throw DeviceEnrollmentException.StorageFailure("Unable to clear the Bridge enrollment reference")
        }
    }

    private fun validateEndpoint(bridgeUrl: String, fingerprint: String) {
        val uri = URI(bridgeUrl)
        require(uri.scheme.equals("https", ignoreCase = true))
        require(uri.host.isNullOrBlank().not() && uri.port in 1..65535)
        require(uri.rawUserInfo == null && uri.rawQuery == null && uri.rawFragment == null)
        require(uri.rawPath.isNullOrEmpty() || uri.rawPath == "/")
        val host = uri.host!!.removePrefix("[").removeSuffix("]").lowercase()
        require(host != "localhost" && !host.endsWith(".localhost"))
        if (host.contains(":")) {
            val address = InetAddress.getByName(host)
            require(!address.isAnyLocalAddress && !address.isLoopbackAddress && !address.isMulticastAddress)
        } else if (host.all { it.isDigit() || it == '.' }) {
            val parts = host.split(".")
            require(parts.size == 4 && parts.all { part ->
                val octet = part.toIntOrNull()
                part.isNotEmpty() && !(part.length > 1 && part.startsWith("0")) &&
                    part.all { it.isDigit() } && octet != null && octet in 0..255
            })
            val first = parts.first().toInt()
            require(first != 0 && first != 127 && first !in 224..255)
        }
        BridgeTlsPinning.parseSha256Fingerprint(fingerprint)
    }

    companion object {
        private const val PREFERENCES = "glafira_bridge_enrollment"
        private const val DEVICE_ID = "server_device_id"
        private const val BRIDGE_URL = "bridge_url"
        private const val CERTIFICATE_SHA256 = "certificate_sha256"
        private val DEVICE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{20,64}$")
    }
}

sealed class DeviceEnrollmentException(message: String, cause: Throwable? = null) : Exception(message, cause) {
    class Corrupt(message: String, cause: Throwable? = null) : DeviceEnrollmentException(message, cause)
    class StorageFailure(message: String, cause: Throwable? = null) : DeviceEnrollmentException(message, cause)
}
