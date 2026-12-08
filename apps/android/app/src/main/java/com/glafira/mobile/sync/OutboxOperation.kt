package com.glafira.mobile.sync

import java.security.MessageDigest

/**
 * Immutable, credential-free representation of one small offline operation.
 *
 * Persistence, delivery and acknowledgement belong to separate adapters.
 */
class OutboxOperation private constructor(
    val operationId: String,
    val idempotencyKey: String,
    val ownerId: String,
    val deviceId: String,
    val sessionId: String,
    val domain: String,
    val aggregateId: String,
    val operationType: String,
    val schemaVersion: Int,
    payload: ByteArray,
    val baseVersion: Long?,
    val expiresAtEpochMillis: Long,
    val correlationId: String?,
    val causationId: String?
) {
    private val payloadBytes = payload.copyOf()

    /** Returns a copy so callers cannot mutate the accepted operation. */
    val payload: ByteArray
        get() = payloadBytes.copyOf()

    /** Lowercase hexadecimal SHA-256 of the exact payload bytes. */
    val payloadHashSha256: String = sha256(payloadBytes)

    companion object {
        const val MAX_INLINE_PAYLOAD_BYTES: Int = 1024 * 1024

        fun create(
            operationId: String,
            idempotencyKey: String,
            ownerId: String,
            deviceId: String,
            sessionId: String,
            domain: String,
            aggregateId: String,
            operationType: String,
            schemaVersion: Int,
            payload: ByteArray,
            baseVersion: Long? = null,
            expiresAtEpochMillis: Long,
            correlationId: String? = null,
            causationId: String? = null
        ): OutboxOperation {
            requireIdentifier("operationId", operationId)
            requireIdentifier("idempotencyKey", idempotencyKey)
            requireIdentifier("ownerId", ownerId)
            requireIdentifier("deviceId", deviceId)
            requireIdentifier("sessionId", sessionId)
            requireIdentifier("domain", domain)
            requireIdentifier("aggregateId", aggregateId)
            requireIdentifier("operationType", operationType)
            require(schemaVersion > 0) { "schemaVersion must be positive" }
            require(payload.isNotEmpty()) { "payload must not be empty" }
            require(payload.size <= MAX_INLINE_PAYLOAD_BYTES) {
                "payload exceeds the 1 MiB inline limit"
            }
            require(baseVersion == null || baseVersion >= 0) {
                "baseVersion must be non-negative"
            }
            require(expiresAtEpochMillis > 0) {
                "expiresAtEpochMillis must be positive"
            }
            requireOptionalIdentifier("correlationId", correlationId)
            requireOptionalIdentifier("causationId", causationId)

            return OutboxOperation(
                operationId = operationId,
                idempotencyKey = idempotencyKey,
                ownerId = ownerId,
                deviceId = deviceId,
                sessionId = sessionId,
                domain = domain,
                aggregateId = aggregateId,
                operationType = operationType,
                schemaVersion = schemaVersion,
                payload = payload,
                baseVersion = baseVersion,
                expiresAtEpochMillis = expiresAtEpochMillis,
                correlationId = correlationId,
                causationId = causationId
            )
        }

        private fun requireIdentifier(name: String, value: String) {
            require(value.isNotBlank()) { "$name must not be blank" }
        }

        private fun requireOptionalIdentifier(name: String, value: String?) {
            require(value == null || value.isNotBlank()) { "$name must not be blank" }
        }

        private fun sha256(value: ByteArray): String {
            return MessageDigest.getInstance("SHA-256")
                .digest(value)
                .joinToString(separator = "") { byte ->
                    "%02x".format(byte.toInt() and 0xff)
                }
        }
    }
}
