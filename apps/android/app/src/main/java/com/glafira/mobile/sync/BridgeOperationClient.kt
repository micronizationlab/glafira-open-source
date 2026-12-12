package com.glafira.mobile.sync

import com.glafira.mobile.bridge.BridgeTlsPinning
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import javax.net.ssl.SSLException
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import javax.net.ssl.HttpsURLConnection

/**
 * Authenticated, certificate-pinned transport for the existing Core Lite
 * operation intake and receipt lookup routes.
 *
 * This class never acknowledges or deletes an outbox row. Callers must verify
 * the returned operation identity and terminal status, then create the
 * VerifiedDurableAcknowledgement at the sync boundary.
 */
class BridgeOperationClient(
    private val endpoint: String,
    private val certificateSha256: String,
    private val accessTokenProvider: DeviceSessionTokenProvider,
    private val connectionFactory: (URL) -> HttpsURLConnection = { url ->
        url.openConnection() as HttpsURLConnection
    },
) : OperationTransport {
    init {
        val parsed = URL(endpoint)
        require(parsed.protocol == "https" && parsed.host.isNotBlank()) {
            "Bridge endpoint must be an HTTPS URL"
        }
        require(parsed.userInfo == null && parsed.query == null && parsed.ref == null) {
            "Bridge endpoint must not contain credentials, query or fragment"
        }
        BridgeTlsPinning.parseSha256Fingerprint(certificateSha256)
    }

    override fun submit(operation: OutboxOperation): OperationReceipt {
        require(operation.baseVersion != null) { "Core Lite requires an explicit baseVersion" }
        require(operation.deviceSequence != null) { "Core Lite requires an explicit deviceSequence" }
        return request(
            method = "POST",
            path = OPERATIONS_PATH,
            body = JSONObject()
                .put("operation_id", operation.operationId)
                .put("idempotency_key", operation.idempotencyKey)
                .put("domain", operation.domain)
                .put("aggregate_id", operation.aggregateId)
                .put("operation_type", operation.operationType)
                .put("schema_version", operation.schemaVersion)
                .put("payload", JSONObject(String(operation.payload, StandardCharsets.UTF_8)))
                .put("base_version", operation.baseVersion)
                .put("device_sequence", operation.deviceSequence)
                .put("causal_parent_id", operation.causationId.takeUnless { it.isNullOrBlank() })
                .toString(),
        ).also { receipt ->
            requireMatches(operation, receipt)
        }
    }

    /** Resolve an unknown submission outcome before any retry of its side effect. */
    override fun lookup(operation: OutboxOperation): OperationReceipt? {
        val encodedId = URLEncoder.encode(operation.operationId, StandardCharsets.UTF_8.name())
        val receipt = try {
            request("GET", "$OPERATIONS_PATH/$encodedId", null)
        } catch (error: OperationTransportException) {
            if (error.httpStatus == 404) return null
            throw error
        }
        requireMatches(operation, receipt)
        return receipt
    }

    private fun request(method: String, path: String, body: String?): OperationReceipt {
        val token = accessTokenProvider.accessToken()
        require(token.isNotBlank() && !token.any(Char::isWhitespace)) {
            "A valid device session token is required"
        }
        val url = URL(endpoint.trimEnd('/') + path)
        var connection: HttpsURLConnection? = null
        try {
            val active = connectionFactory(url)
            connection = active
            BridgeTlsPinning.configure(active, certificateSha256)
            active.requestMethod = method
            active.connectTimeout = CONNECT_TIMEOUT_MILLIS
            active.readTimeout = READ_TIMEOUT_MILLIS
            active.useCaches = false
            active.instanceFollowRedirects = false
            active.setRequestProperty("Accept", "application/json")
            active.setRequestProperty("Authorization", "Bearer $token")
            active.setRequestProperty("Cache-Control", "no-store")
            if (body != null) {
                val bytes = body.toByteArray(StandardCharsets.UTF_8)
                require(bytes.size <= MAX_REQUEST_BYTES) { "Operation request exceeds the size limit" }
                active.doOutput = true
                active.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                active.setFixedLengthStreamingMode(bytes.size)
                active.outputStream.use { output ->
                    output.write(bytes)
                    output.flush()
                }
                bytes.fill(0)
            }
            val status = active.responseCode
            val stream = if (status in 200..299) active.inputStream else active.errorStream
            val response = stream?.use { readBounded(it, MAX_RESPONSE_BYTES) } ?: ByteArray(0)
            if (status !in 200..299) {
                response.fill(0)
                throw OperationTransportException(
                    "Core Lite operation request failed (HTTP $status)",
                    httpStatus = status,
                )
            }
            return try {
                val json = JSONObject(String(response, StandardCharsets.UTF_8))
                OperationReceipt(
                    operationId = json.getString("operation_id"),
                    idempotencyKey = json.getString("idempotency_key"),
                    requestFingerprintSha256 = json.getString("request_fingerprint"),
                    status = json.getString("status"),
                    committedAt = (json.opt("committed_at") as? String)?.takeIf(String::isNotBlank),
                    failureCode = (json.opt("failure_code") as? String)?.takeIf(String::isNotBlank),
                )
            } catch (error: Exception) {
                throw OperationTransportException("Core Lite returned an invalid operation receipt", cause = error)
            } finally {
                response.fill(0)
            }
        } catch (error: OperationTransportException) {
            if (error.httpStatus == 401 || error.httpStatus == 403) {
                try {
                    accessTokenProvider.invalidate()
                } catch (_: Exception) {
                    // Preserve the authoritative HTTP failure if local cache clearing fails.
                }
            }
            throw error
        } catch (error: SSLException) {
            throw OperationTransportException("Core Lite TLS identity verification failed", cause = error)
        } catch (error: IOException) {
            throw OperationTransportException("Unable to reach Core Lite securely", retryable = true, cause = error)
        } catch (error: Exception) {
            throw OperationTransportException("Core Lite request could not be completed", cause = error)
        } finally {
            connection?.disconnect()
        }
    }

    private fun requireMatches(operation: OutboxOperation, receipt: OperationReceipt) {
        if (receipt.operationId != operation.operationId ||
            receipt.idempotencyKey != operation.idempotencyKey
        ) {
            throw OperationTransportException("Core Lite receipt identity does not match the queued operation")
        }
        val expectedFingerprint = operation.coreRequestFingerprintSha256()
            ?: throw OperationTransportException("Queued operation lacks Core Lite fingerprint fields")
        if (receipt.requestFingerprintSha256 != expectedFingerprint) {
            throw OperationTransportException("Core Lite receipt fingerprint does not match the queued operation")
        }
        if (receipt.status !in TERMINAL_OR_PENDING_STATUSES) {
            throw OperationTransportException("Core Lite returned an unknown operation status")
        }
    }

    private fun readBounded(input: java.io.InputStream, limit: Int): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(2048)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            if (output.size() + count > limit) throw OperationTransportException("Core Lite response exceeded the size limit")
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    companion object {
        private const val OPERATIONS_PATH = "/bridge/v1/operations"
        private const val CONNECT_TIMEOUT_MILLIS = 5000
        private const val READ_TIMEOUT_MILLIS = 8000
        private const val MAX_REQUEST_BYTES = 72 * 1024
        private const val MAX_RESPONSE_BYTES = 16 * 1024
        private val TERMINAL_OR_PENDING_STATUSES = setOf("pending", "applied", "quarantined", "expired")
    }
}

interface OperationTransport {
    fun submit(operation: OutboxOperation): OperationReceipt
    fun lookup(operation: OutboxOperation): OperationReceipt?
}

fun interface DeviceSessionTokenProvider {
    fun accessToken(): String

    /** Clear cached credentials after an authoritative server rejection. */
    fun invalidate() = Unit
}

data class OperationReceipt(
    val operationId: String,
    val idempotencyKey: String,
    val requestFingerprintSha256: String?,
    val status: String,
    val committedAt: String?,
    val failureCode: String?,
)

class OperationTransportException(
    message: String,
    val httpStatus: Int? = null,
    val retryable: Boolean = false,
    cause: Throwable? = null,
) : Exception(message, cause)
