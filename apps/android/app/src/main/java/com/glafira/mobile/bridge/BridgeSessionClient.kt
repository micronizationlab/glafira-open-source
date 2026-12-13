package com.glafira.mobile.bridge

import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.URL
import java.nio.charset.StandardCharsets
import java.time.Instant
import java.util.Base64
import javax.net.ssl.HttpsURLConnection

private const val MAX_SESSION_SECONDS = 900
private const val MAX_CHALLENGE_SECONDS = 60
private const val MAX_SIGNING_MESSAGE_CHARS = 2048
private val CHALLENGE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{24,128}$")
private val TOKEN_PATTERN = Regex("^[A-Za-z0-9_-]{40,128}$")
private val DEVICE_ID_PATTERN = Regex("^[A-Za-z0-9_-]{20,64}$")
private val OWNER_SCOPE_ID_PATTERN = Regex("^owner_[A-Za-z0-9_-]{32}$")
private val ALLOWED_DEVICE_SCOPES = setOf(
    "device:session:self",
    "device:operations:write",
    "device:projects:read",
)

data class DeviceSession(
    val accessToken: String,
    val expiresAt: Instant,
    val scopes: Set<String>,
    val bridgeConnection: BridgeConnection? = null,
    val ownerScopeId: String? = null,
)

class BridgeHttpException(
    val statusCode: Int,
    message: String,
    cause: Throwable? = null,
    val pairingChanged: Boolean = false,
) : IOException(message, cause)

data class DeviceSessionChallenge(
    val challengeId: String,
    val signingMessage: String,
    val deviceId: String,
    val purpose: String,
)

data class ParsedDeviceSession(
    val accessToken: String,
    val expiresInSeconds: Int,
    val scopes: Set<String>,
    val deviceId: String,
    val tokenType: String,
    val ownerScopeId: String?,
)

interface BridgeSessionJsonParser {
    fun parseChallenge(json: String): DeviceSessionChallenge
    fun parseSession(json: String): ParsedDeviceSession
}

class AndroidBridgeSessionJsonParser : BridgeSessionJsonParser {
    override fun parseChallenge(json: String): DeviceSessionChallenge {
        val value = JSONObject(json)
        val challengeId = value.optString("challenge_id")
        val signingMessage = value.optString("signing_message")
        val deviceId = value.optString("device_id")
        val purpose = value.optString("purpose")
        val lifetime = value.optInt("expires_in", 0)
        require(CHALLENGE_ID_PATTERN.matches(challengeId) &&
            DEVICE_ID_PATTERN.matches(deviceId) && purpose == "issue" &&
            signingMessage.isNotBlank() && signingMessage.length <= MAX_SIGNING_MESSAGE_CHARS &&
            lifetime in 1..MAX_CHALLENGE_SECONDS
        ) {
            "Bridge returned an invalid device-session challenge"
        }
        return DeviceSessionChallenge(challengeId, signingMessage, deviceId, purpose)
    }

    override fun parseSession(json: String): ParsedDeviceSession {
        val value = JSONObject(json)
        val token = value.optString("access_token")
        val tokenType = value.optString("token_type")
        val deviceId = value.optString("device_id")
        val lifetime = value.optInt("expires_in", 0)
        val ownerScopeId = value.optString("owner_scope_id").takeIf { it.isNotBlank() }
        if (ownerScopeId != null) {
            require(OWNER_SCOPE_ID_PATTERN.matches(ownerScopeId)) {
                "Bridge returned an invalid owner scope"
            }
        }
        require(TOKEN_PATTERN.matches(token) && tokenType == "Bearer" &&
            DEVICE_ID_PATTERN.matches(deviceId) && lifetime in 1..MAX_SESSION_SECONDS
        ) {
            "Bridge returned an invalid device session"
        }
        val rawScopes = value.optJSONArray("scopes") ?: JSONArray()
        val scopes = buildSet {
            for (index in 0 until rawScopes.length()) {
                val scope = rawScopes.optString(index)
                if (scope.isNotBlank()) add(scope)
            }
        }
        require("device:session:self" in scopes && scopes.all { it in ALLOWED_DEVICE_SCOPES }) {
            "Bridge returned invalid device-session scopes"
        }
        return ParsedDeviceSession(token, lifetime, scopes, deviceId, tokenType, ownerScopeId)
    }

    companion object {
    }
}

interface BridgeReadTransport {
    fun issueSession(): DeviceSession
    fun getJson(path: String, session: DeviceSession): String

    /** POST only to the allowlisted on-demand full-snapshot creation endpoint. */
    fun postJson(path: String, session: DeviceSession): String =
        throw UnsupportedOperationException("Bridge snapshot creation is not supported by this transport")

    /** Stable non-secret identity of the saved pairing, used to isolate local shared caches. */
    fun pairingIdentity(): String? = null
}

class BridgeSessionClient(
    private val identity: DeviceIdentityProvider,
    private val connectionStore: BridgeConnectionProvider,
    private val connectionFactory: (URL) -> HttpsURLConnection = { url ->
        url.openConnection() as HttpsURLConnection
    },
    private val parser: BridgeSessionJsonParser = AndroidBridgeSessionJsonParser(),
    private val now: () -> Instant = { Instant.now() },
    private val onAuthenticatedSession: (String, BridgeConnection) -> Unit = { _, _ -> },
) : BridgeReadTransport {
    override fun issueSession(): DeviceSession {
        val bridge = connectionStore.load()
            ?: throw IllegalStateException("Android is not paired with a GLAFIRA Bridge")
        val challengePath = "/bridge/v1/devices/" + bridge.deviceId + "/session/challenge"
        val challenge = parser.parseChallenge(
            requestJson(bridge, "POST", challengePath, null, null, 201)
        )
        require(challenge.deviceId == bridge.deviceId && challenge.purpose == "issue") {
            "Bridge returned a challenge for a different device or purpose"
        }
        requireCurrentPairing(bridge)
        val signingBytes = challenge.signingMessage.toByteArray(StandardCharsets.UTF_8)
        val signature = try {
            identity.sign(signingBytes)
        } finally {
            signingBytes.fill(0)
        }
        val body = try {
            require(signature.size == ED25519_SIGNATURE_BYTES) {
                "Device identity returned an invalid Ed25519 signature"
            }
            require(CHALLENGE_ID_PATTERN.matches(challenge.challengeId)) {
                "Bridge returned an invalid challenge identifier"
            }
            val signatureBase64 = Base64.getEncoder().encodeToString(signature)
            """{"challenge_id":"${challenge.challengeId}","signature":"$signatureBase64"}"""
                .toByteArray(StandardCharsets.UTF_8)
        } finally {
            signature.fill(0)
        }
        requireCurrentPairing(bridge)
        val issuedAt = now()
        val parsedSession = try {
            parser.parseSession(
                requestJson(bridge, "POST", SESSION_PATH, body, null, 201)
            )
        } finally {
            body.fill(0)
        }
        require(parsedSession.deviceId == bridge.deviceId && parsedSession.tokenType == "Bearer") {
            "Bridge issued a session for a different device or token type"
        }
        requireCurrentPairing(bridge)
        parsedSession.ownerScopeId?.let { ownerScopeId ->
            onAuthenticatedSession(ownerScopeId, bridge)
        }
        return DeviceSession(
            accessToken = parsedSession.accessToken,
            expiresAt = issuedAt.plusSeconds(parsedSession.expiresInSeconds.toLong()),
            scopes = parsedSession.scopes,
            bridgeConnection = bridge,
            ownerScopeId = parsedSession.ownerScopeId,
        )
    }

    private fun requireCurrentPairing(expected: BridgeConnection) {
        val current = connectionStore.load()
        if (current != expected) {
            throw BridgeHttpException(409, "Bridge pairing changed during device-session issuance", pairingChanged = true)
        }
    }

    override fun getJson(path: String, session: DeviceSession): String {
        require(READ_PATH_PATTERN.matches(path)) { "Bridge read path is not allowlisted" }
        val issuedFor = session.bridgeConnection
            ?: throw BridgeHttpException(401, "Device session is not bound to a saved Bridge pairing")
        val current = connectionStore.load()
            ?: throw IllegalStateException("Android is not paired with a GLAFIRA Bridge")
        if (current != issuedFor) {
            throw BridgeHttpException(409, "Bridge pairing changed; obtain a new device session", pairingChanged = true)
        }
        return requestJson(
            issuedFor, "GET", path, null, session.accessToken, 200,
            responseLimit = MAX_SHARED_RESPONSE_BYTES,
        )
    }

    override fun pairingIdentity(): String? =
        connectionStore.load()?.let { it.bridgeUrl + "\n" + it.deviceId + "\n" + it.certificateSha256 }

    override fun postJson(path: String, session: DeviceSession): String {
        require(SNAPSHOT_CREATE_PATH_PATTERN.matches(path)) {
            "Bridge snapshot creation path is not allowlisted"
        }
        val issuedFor = session.bridgeConnection
            ?: throw BridgeHttpException(401, "Device session is not bound to a saved Bridge pairing")
        val current = connectionStore.load()
            ?: throw IllegalStateException("Android is not paired with a GLAFIRA Bridge")
        if (current != issuedFor) {
            throw BridgeHttpException(409, "Bridge pairing changed; obtain a new device session", pairingChanged = true)
        }
        return requestJson(
            issuedFor, "POST", path, null, session.accessToken, 200,
            responseLimit = MAX_SHARED_RESPONSE_BYTES,
        )
    }

    private fun requestJson(
        bridge: BridgeConnection,
        method: String,
        path: String,
        body: ByteArray?,
        bearerToken: String?,
        expectedStatus: Int,
        responseLimit: Int = MAX_SESSION_RESPONSE_BYTES,
    ): String {
        val endpoint = URL(bridge.bridgeUrl.trimEnd('/') + path)
        var connection: HttpsURLConnection? = null
        try {
            val active = connectionFactory(endpoint)
            connection = active
            BridgeTlsPinning.configure(active, bridge.certificateSha256)
            active.requestMethod = method
            active.connectTimeout = CONNECT_TIMEOUT_MILLIS
            active.readTimeout = READ_TIMEOUT_MILLIS
            active.useCaches = false
            active.instanceFollowRedirects = false
            active.setRequestProperty("Accept", "application/json")
            active.setRequestProperty("Cache-Control", "no-store")
            if (bearerToken != null) {
                active.setRequestProperty("Authorization", "Bearer " + bearerToken)
            }
            if (body != null) {
                active.doOutput = true
                active.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                active.setFixedLengthStreamingMode(body.size)
                active.outputStream.use { output ->
                    output.write(body)
                    output.flush()
                }
            }

            val status = active.responseCode
            if (status != expectedStatus) {
                throw BridgeHttpException(status, when (status) {
                    401 -> "Device session expired or device is not trusted"
                    403 -> "Owner has not granted project and task read access"
                    404 -> "Shared item was not found"
                    409 -> "Device session challenge is no longer valid"
                    429 -> "Bridge request limit reached; wait and retry"
                    in 500..599 -> "Core Lite is temporarily unavailable"
                    else -> "Bridge request failed (HTTP $status)"
                })
            }
            val response = active.inputStream.use { input -> readBounded(input, responseLimit) }
            try {
                val json = String(response, StandardCharsets.UTF_8)
                if (json.isBlank()) {
                    throw BridgeHttpException(status, "Bridge returned an empty response")
                }
                if (connectionStore.load() != bridge) {
                    throw BridgeHttpException(
                        409,
                        "Bridge pairing changed while the request was in flight",
                        pairingChanged = true,
                    )
                }
                return json
            } finally {
                response.fill(0)
            }
        } catch (error: BridgeHttpException) {
            throw error
        } catch (error: Exception) {
            throw BridgeHttpException(0, "Unable to connect securely to the GLAFIRA Bridge", error)
        } finally {
            connection?.disconnect()
        }
    }

    private fun readBounded(input: java.io.InputStream, limit: Int): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(2048)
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
        private const val SESSION_PATH = "/bridge/v1/session"
        private const val ED25519_SIGNATURE_BYTES = 64
        private const val MAX_SESSION_RESPONSE_BYTES = 64 * 1024
        private const val MAX_SHARED_RESPONSE_BYTES = 4 * 1024 * 1024
        private const val CONNECT_TIMEOUT_MILLIS = 5000
        private const val READ_TIMEOUT_MILLIS = 8000
        private val READ_PATH_PATTERN = Regex(
            "^/bridge/v1/(?:" +
                "(?:projects|tasks)(?:\\?limit=10(?:&cursor=[A-Za-z0-9_-]{1,512})?)?|" +
                "(?:projects|tasks)/[A-Za-z0-9][A-Za-z0-9._:-]{0,127}|" +
                "changes/(?:projects|tasks)\\?limit=32(?:&cursor=[A-Za-z0-9_-]{1,512})?|" +
                "snapshots/[0-9a-f]{32}\\?limit=250(?:&cursor=[A-Za-z0-9_-]{1,512})?" +
                ")$"
        )
        private val SNAPSHOT_CREATE_PATH_PATTERN =
            Regex("^/bridge/v1/snapshots\\?limit=250$")
    }
}
