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

/** Acquires and stores short-lived sessions using the existing Core proof-bound protocol. */
class BridgeSessionClient(
    private val identity: DeviceIdentityProvider,
    private val enrollmentStore: DeviceEnrollmentStore,
    private val tokenStore: BridgeSessionTokenStore,
    private val connectionFactory: (URL) -> HttpsURLConnection = { url ->
        url.openConnection() as HttpsURLConnection
    },
    private val now: () -> Instant = { Instant.now() },
) {
    /** Returns a cached unexpired token or obtains a fresh proof-bound session. */
    fun accessToken(): String {
        val enrollment = enrollmentStore.load()
            ?: throw BridgeSessionClientException.EnrollmentRequired("Pair this Android device with Core Lite first")
        tokenStore.load(enrollment.deviceId, now())?.let { return it.accessToken }

        val challenge = requestJson(
            enrollment = enrollment,
            path = "/bridge/v1/devices/${enrollment.deviceId}/session/challenge",
            body = null,
            expectedStatus = HttpURLConnection.HTTP_CREATED,
        )
        val challengeId = challenge.optString("challenge_id")
        val signingMessage = challenge.optString("signing_message")
        val challengeDeviceId = challenge.optString("device_id")
        val challengePurpose = challenge.optString("purpose")
        val challengeExpiresIn = challenge.optLong("expires_in", -1L)
        if (!challengeId.matches(CHALLENGE_ID_PATTERN) ||
            challengeDeviceId != enrollment.deviceId ||
            challengePurpose != "issue" ||
            challengeExpiresIn !in 1..MAX_CHALLENGE_SECONDS ||
            signingMessage.isBlank() || signingMessage.length > MAX_SIGNING_MESSAGE_CHARS
        ) {
            throw BridgeSessionClientException.InvalidResponse("Core Lite returned an invalid device-session challenge")
        }

        val signature = identity.sign(signingMessage.toByteArray(StandardCharsets.UTF_8))
        val requestBody = try {
            require(signature.size == ED25519_SIGNATURE_BYTES) {
                "Android Keystore returned an invalid device proof"
            }
            JSONObject()
                .put("challenge_id", challengeId)
                .put("signature", Base64.getEncoder().encodeToString(signature))
                .toString()
                .toByteArray(StandardCharsets.UTF_8)
        } finally {
            signature.fill(0)
        }

        val issuedAt = now()
        val issued = requestJson(
            enrollment = enrollment,
            path = "/bridge/v1/session",
            body = requestBody,
            expectedStatus = HttpURLConnection.HTTP_CREATED,
        )
        val token = issued.optString("access_token")
        val tokenType = issued.optString("token_type")
        val returnedDeviceId = issued.optString("device_id")
        val expiresIn = issued.optLong("expires_in", -1L)
        if (!TOKEN_PATTERN.matches(token) || tokenType != "Bearer" ||
            returnedDeviceId != enrollment.deviceId || expiresIn !in 1..MAX_SESSION_SECONDS
        ) {
            throw BridgeSessionClientException.InvalidResponse("Core Lite returned invalid session metadata")
        }
        val scopes = issued.optJSONArray("scopes")
            ?: throw BridgeSessionClientException.InvalidResponse("Core Lite omitted session scopes")
        val scopeValues = (0 until scopes.length()).map { scopes.optString(it) }
        if ("device:session:self" !in scopeValues ||
            scopeValues.any { it !in ALLOWED_DEVICE_SCOPES } ||
            scopeValues.distinct().size != scopeValues.size
        ) {
            throw BridgeSessionClientException.InvalidResponse("Core Lite returned invalid session scopes")
        }
        val expiresAt = issuedAt.plusSeconds(expiresIn)
        tokenStore.save(enrollment.deviceId, token, expiresAt)
        return token
    }

    /** Called by a transport after an authoritative 401/403 or device revocation. */
    fun invalidateCachedToken() {
        tokenStore.clear()
    }

    /** Local logout always clears ciphertext; server revocation is best-effort. */
    fun logout(): Boolean {
        val enrollment = enrollmentStore.load()
        if (enrollment == null) {
            tokenStore.clear()
            return true
        }
        val session = try {
            tokenStore.load(enrollment.deviceId, now())
        } catch (_: BridgeSessionTokenStoreException) {
            tokenStore.clear()
            return false
        }
        if (session == null) {
            tokenStore.clear()
            return true
        }
        return try {
            requestNoContent(
                enrollment = enrollment,
                path = "/bridge/v1/session/logout",
                bearerToken = session.accessToken,
            )
            tokenStore.clear()
            true
        } catch (_: Exception) {
            tokenStore.clear()
            false
        }
    }

    private fun requestJson(
        enrollment: DeviceEnrollment,
        path: String,
        body: ByteArray?,
        expectedStatus: Int,
    ): JSONObject {
        val response = request(
            enrollment = enrollment,
            path = path,
            body = body,
            expectedStatus = expectedStatus,
            bearerToken = null,
        )
        return try {
            JSONObject(String(response, StandardCharsets.UTF_8))
        } catch (error: Exception) {
            throw BridgeSessionClientException.InvalidResponse("Core Lite returned an invalid session response", error)
        } finally {
            response.fill(0)
        }
    }

    private fun requestNoContent(
        enrollment: DeviceEnrollment,
        path: String,
        bearerToken: String,
    ) {
        request(
            enrollment = enrollment,
            path = path,
            body = null,
            expectedStatus = HttpURLConnection.HTTP_NO_CONTENT,
            bearerToken = bearerToken,
        ).fill(0)
    }

    private fun request(
        enrollment: DeviceEnrollment,
        path: String,
        body: ByteArray?,
        expectedStatus: Int,
        bearerToken: String?,
    ): ByteArray {
        require(path.startsWith("/") && !path.startsWith("//")) { "Bridge session path is invalid" }
        val endpoint = URL(enrollment.bridgeUrl.trimEnd('/') + path)
        var connection: HttpsURLConnection? = null
        try {
            val active = connectionFactory(endpoint)
            connection = active
            BridgeTlsPinning.configure(active, enrollment.certificateSha256)
            active.requestMethod = "POST"
            active.connectTimeout = CONNECT_TIMEOUT_MILLIS
            active.readTimeout = READ_TIMEOUT_MILLIS
            active.doOutput = true
            active.useCaches = false
            active.instanceFollowRedirects = false
            active.setRequestProperty("Accept", "application/json")
            active.setRequestProperty("Cache-Control", "no-store")
            bearerToken?.let { active.setRequestProperty("Authorization", "Bearer $it") }
            if (body != null) {
                active.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                active.setFixedLengthStreamingMode(body.size)
                active.outputStream.use { output ->
                    output.write(body)
                    output.flush()
                }
            } else {
                // The challenge and logout routes are explicitly bodyless at the Bridge boundary.
                active.setFixedLengthStreamingMode(0)
                active.outputStream.use { it.flush() }
            }
            val status = active.responseCode
            if (status != expectedStatus) {
                throw BridgeSessionClientException.HttpFailure(status)
            }
            if (expectedStatus == HttpURLConnection.HTTP_NO_CONTENT) return ByteArray(0)
            return active.inputStream.use { readBounded(it, MAX_RESPONSE_BYTES) }
        } catch (error: BridgeSessionClientException) {
            throw error
        } catch (error: Exception) {
            throw BridgeSessionClientException.TransportFailure("Unable to connect securely to the GLAFIRA Bridge", error)
        } finally {
            body?.fill(0)
            connection?.disconnect()
        }
    }

    private fun readBounded(input: java.io.InputStream, limit: Int): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(1024)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            if (output.size() + count > limit) throw IOException("Bridge response exceeded the size limit")
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    companion object {
        private const val CONNECT_TIMEOUT_MILLIS = 5000
        private const val READ_TIMEOUT_MILLIS = 8000
        private const val MAX_RESPONSE_BYTES = 8192
        private const val MAX_SIGNING_MESSAGE_CHARS = 2048
        private const val MAX_SESSION_SECONDS = 24 * 60 * 60L
        private const val MAX_CHALLENGE_SECONDS = 10 * 60L
        private const val ED25519_SIGNATURE_BYTES = 64
        private val CHALLENGE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{24,128}$")
        private val TOKEN_PATTERN = Regex("^[A-Za-z0-9_-]{32,128}$")
        private val ALLOWED_DEVICE_SCOPES = setOf(
            "device:session:self",
            "device:operations:write",
            "device:projects:read",
            "device:tasks:read",
        )
    }
}

sealed class BridgeSessionClientException(message: String, cause: Throwable? = null) :
    Exception(message, cause) {
    class EnrollmentRequired(message: String) : BridgeSessionClientException(message)
    class InvalidResponse(message: String, cause: Throwable? = null) : BridgeSessionClientException(message, cause)
    class HttpFailure(val statusCode: Int) : BridgeSessionClientException(
        when (statusCode) {
            HttpURLConnection.HTTP_UNAUTHORIZED, HttpURLConnection.HTTP_FORBIDDEN ->
                "Core Lite has not approved this device or its session is no longer valid"
            429 -> "Core Lite session capacity is temporarily exhausted"
            in 500..599 -> "Core Lite is temporarily unavailable"
            else -> "Bridge session request failed"
        }
    )
    class TransportFailure(message: String, cause: Throwable? = null) : BridgeSessionClientException(message, cause)
}
