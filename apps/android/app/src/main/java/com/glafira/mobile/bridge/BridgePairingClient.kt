package com.glafira.mobile.bridge

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.nio.charset.StandardCharsets
import java.time.Instant
import java.util.Base64
import javax.net.ssl.HttpsURLConnection

/**
 * Minimal device claim client for the existing Core Lite Bridge pairing route.
 *
 * A successful response means only that Core Lite recorded a pending claim.
 * It does not grant trust or issue a device session.
 */
class BridgePairingClient(
    private val identity: DeviceIdentityProvider,
    private val connectionFactory: (URL) -> HttpsURLConnection = { url ->
        url.openConnection() as HttpsURLConnection
    },
    private val now: () -> Instant = { Instant.now() },
    private val enrollmentStore: DeviceEnrollmentStore? = null,
) {
    fun claim(
        payload: PairingQrPayload,
        deviceName: String,
    ): PendingDeviceClaim {
        require(payload.expiresAt.isAfter(now())) { "Pairing QR payload has expired" }
        val normalizedName = deviceName.trim()
        require(normalizedName.isNotEmpty() && normalizedName.length <= MAX_DEVICE_NAME_LENGTH) {
            "Device name must contain 1 to 80 characters"
        }
        require(normalizedName.none { it.code < 32 || it.code == 127 }) {
            "Device name must not contain control characters"
        }

        val device = identity.getOrCreateIdentity()
        val endpoint = URL(payload.bridgeUrl.trimEnd('/') + CLAIM_PATH)
        val signature = identity.sign(payload.challenge.toByteArray(StandardCharsets.UTF_8))
        val requestBody = try {
            require(signature.size == ED25519_SIGNATURE_BYTES) {
                "Device identity returned an invalid Ed25519 signature"
            }
            JSONObject()
                .put("pairing_code", payload.pairingCode)
                .put("device_name", normalizedName)
                .put("public_key", device.publicKeyBase64)
                .put("signature", Base64.getEncoder().encodeToString(signature))
                .toString()
                .toByteArray(StandardCharsets.UTF_8)
        } finally {
            signature.fill(0)
        }
        if (requestBody.size > MAX_REQUEST_BYTES) {
            requestBody.fill(0)
            throw IllegalArgumentException("Pairing claim request is too large")
        }

        var connection: HttpsURLConnection? = null
        try {
            val activeConnection = connectionFactory(endpoint)
            connection = activeConnection
            // Pin only the certificate leaf supplied by the owner-generated QR.
            // Do not replace the default hostname verifier.
            BridgeTlsPinning.configure(activeConnection, payload.certificateSha256)
            activeConnection.requestMethod = "POST"
            activeConnection.connectTimeout = CONNECT_TIMEOUT_MILLIS
            activeConnection.readTimeout = READ_TIMEOUT_MILLIS
            activeConnection.doOutput = true
            activeConnection.useCaches = false
            activeConnection.instanceFollowRedirects = false
            activeConnection.setRequestProperty("Accept", "application/json")
            activeConnection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            activeConnection.setRequestProperty("Cache-Control", "no-store")
            activeConnection.setFixedLengthStreamingMode(requestBody.size)

            activeConnection.outputStream.use { output ->
                output.write(requestBody)
                output.flush()
            }

            val status = activeConnection.responseCode
            if (status != HttpURLConnection.HTTP_ACCEPTED) {
                throw PairingClientException(
                    when (status) {
                        HttpURLConnection.HTTP_UNAUTHORIZED,
                        HttpURLConnection.HTTP_FORBIDDEN -> "Bridge rejected the pairing claim"
                        HttpURLConnection.HTTP_CONFLICT -> "Pairing code is invalid, expired or already used"
                        429 -> "Too many pairing attempts; wait and retry"
                        in 500..599 -> "Core Lite is temporarily unavailable"
                        else -> "Bridge pairing request failed (HTTP $status)"
                    },
                )
            }

            val response = activeConnection.inputStream.use { input ->
                readBounded(input, MAX_RESPONSE_BYTES)
            }
            val result = try {
                JSONObject(String(response, StandardCharsets.UTF_8))
            } catch (error: Exception) {
                throw PairingClientException("Bridge returned an invalid pairing response", error)
            }
            val deviceId = result.optString("device_id")
            val state = result.optString("status")
            if (!DEVICE_ID_PATTERN.matches(deviceId) || state != PENDING_STATUS) {
                throw PairingClientException("Bridge did not confirm a pending device claim")
            }
            enrollmentStore?.save(payload, deviceId)
            return PendingDeviceClaim(deviceId = deviceId)
        } catch (error: PairingClientException) {
            throw error
        } catch (error: Exception) {
            throw PairingClientException("Unable to connect securely to the GLAFIRA Bridge", error)
        } finally {
            // The body contains a one-time claim and proof; discard the in-memory copy.
            requestBody.fill(0)
            connection?.disconnect()
        }
    }

    private fun readBounded(input: java.io.InputStream, limit: Int): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(1024)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            if (output.size() + count > limit) {
                throw IOException("Bridge response exceeded the size limit")
            }
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    companion object {
        private const val CLAIM_PATH = "/bridge/v1/pairing/claim"
        private const val MAX_DEVICE_NAME_LENGTH = 80
        private const val MAX_REQUEST_BYTES = 4096
        private const val MAX_RESPONSE_BYTES = 8192
        private const val CONNECT_TIMEOUT_MILLIS = 5000
        private const val READ_TIMEOUT_MILLIS = 8000
        private const val ED25519_SIGNATURE_BYTES = 64
        private const val PENDING_STATUS = "pending"
        private val DEVICE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{20,64}$")
    }
}

interface DeviceIdentityProvider {
    fun getOrCreateIdentity(): DeviceIdentity
    fun sign(challenge: ByteArray): ByteArray
}

data class PendingDeviceClaim(val deviceId: String)

class PairingClientException(message: String, cause: Throwable? = null) : Exception(message, cause)
