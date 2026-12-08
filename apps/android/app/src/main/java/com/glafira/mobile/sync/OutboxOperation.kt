package com.glafira.mobile.sync

import java.math.BigDecimal
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.util.Collections

/**
 * Immutable, credential-field-free representation of one offline operation.
 *
 * Payloads are JSON objects validated with the same reserved-secret-key policy
 * as Mother Core. The canonical JSON bytes and digest are stable across retries.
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
    payload: Map<String, Any?>,
    val payloadJson: String,
    val baseVersion: Long,
    val deviceSequence: Long,
    val createdAtEpochMillis: Long,
    val expiresAtEpochMillis: Long,
    val correlationId: String?,
    val causationId: String?
) {
    /** Nested maps and lists are copied and exposed through unmodifiable wrappers. */
    val payload: Map<String, Any?> = freezeObject(payload)

    /** Lowercase hexadecimal SHA-256 of canonical UTF-8 JSON, matching Core Lite. */
    val payloadHashSha256: String = sha256(payloadJson.toByteArray(StandardCharsets.UTF_8))

    companion object {
        const val MAX_INLINE_PAYLOAD_BYTES: Int = 64 * 1024
        const val IDEMPOTENCY_HORIZON_MILLIS: Long = 90L * 24L * 60L * 60L * 1000L
        private val IDENTIFIER = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
        private val SECRET_KEY_PARTS = listOf(
            "password", "passwd", "secret", "token", "apikey", "privatekey",
            "credential", "authorization", "bearer", "recovery", "mnemonic",
            "seedphrase", "signingkey", "encryptionkey"
        )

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
            payload: Map<String, Any?>,
            baseVersion: Long,
            deviceSequence: Long,
            expiresAtEpochMillis: Long,
            createdAtEpochMillis: Long = System.currentTimeMillis(),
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
            require(baseVersion >= 0L) { "baseVersion must be non-negative" }
            require(deviceSequence > 0L) { "deviceSequence must be positive" }
            require(createdAtEpochMillis > 0L) { "createdAtEpochMillis must be positive" }
            require(expiresAtEpochMillis > createdAtEpochMillis) {
                "expiresAtEpochMillis must be after createdAtEpochMillis"
            }
            require(expiresAtEpochMillis - createdAtEpochMillis <= IDEMPOTENCY_HORIZON_MILLIS) {
                "expiry exceeds the 90-day idempotency horizon"
            }
            requireOptionalIdentifier("correlationId", correlationId)
            requireOptionalIdentifier("causationId", causationId)

            val canonicalPayload = canonicalObject(payload)
            val payloadBytes = canonicalPayload.toByteArray(StandardCharsets.UTF_8)
            require(payloadBytes.isNotEmpty()) { "payload must not be empty" }
            require(payloadBytes.size <= MAX_INLINE_PAYLOAD_BYTES) {
                "payload exceeds the 64 KiB Core Lite journal limit"
            }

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
                payloadJson = canonicalPayload,
                baseVersion = baseVersion,
                deviceSequence = deviceSequence,
                createdAtEpochMillis = createdAtEpochMillis,
                expiresAtEpochMillis = expiresAtEpochMillis,
                correlationId = correlationId,
                causationId = causationId
            )
        }

        private fun requireIdentifier(name: String, value: String) {
            require(IDENTIFIER.matches(value)) {
                "$name must match the Core Lite identifier format (1-128 safe characters)"
            }
        }

        private fun requireOptionalIdentifier(name: String, value: String?) {
            require(value == null || IDENTIFIER.matches(value)) {
                "$name must be null or a valid Core Lite identifier"
            }
        }

        private fun canonicalObject(value: Map<String, Any?>): String {
            require(value.isNotEmpty()) { "payload must be a non-empty JSON object" }
            return value.keys.sorted().joinToString(prefix = "{", postfix = "}", separator = ",") { key ->
                require(!containsSecretKey(key)) { "payload must not contain credential or secret fields" }
                "${quoteJsonString(key)}:${canonicalValue(value[key])}"
            }
        }

        private fun canonicalValue(value: Any?): String = when (value) {
            null -> "null"
            is String -> quoteJsonString(value)
            is Boolean -> value.toString()
            is Byte, is Short, is Int, is Long -> value.toString()
            is Float -> {
                require(value.isFinite()) { "JSON numbers must be finite" }
                canonicalFloatingPoint(value.toString())
            }
            is Double -> {
                require(value.isFinite()) { "JSON numbers must be finite" }
                canonicalFloatingPoint(value.toString())
            }
            is Map<*, *> -> {
                val entries = value.entries.associate { (key, item) ->
                    require(key is String) { "JSON object keys must be strings" }
                    key to item
                }
                canonicalObject(entries)
            }
            is List<*> -> value.joinToString(prefix = "[", postfix = "]", separator = ",") {
                canonicalValue(it)
            }
            else -> throw IllegalArgumentException("payload contains a value not representable as JSON")
        }

        /**
         * Match Python json.dumps number notation for finite JVM floating values:
         * fixed notation for [1e-4, 1e16), otherwise lowercase exponent notation
         * with an explicit sign and at least two exponent digits.
         */
        /** Match Python json.dumps(ensure_ascii=false) string escaping. */
        private fun quoteJsonString(value: String): String = buildString(value.length + 2) {
            append('"')
            value.forEach { character ->
                when (character) {
                    '"' -> append("\\\"")
                    '\\\\' -> append("\\\\\\\\")
                    '\\b' -> append("\\\\b")
                    '\\u000c' -> append("\\\\f")
                    '\\n' -> append("\\\\n")
                    '\\r' -> append("\\\\r")
                    '\\t' -> append("\\\\t")
                    else -> if (character.code < 0x20) {
                        append("\\\\u")
                        append(character.code.toString(16).padStart(4, '0'))
                    } else {
                        append(character)
                    }
                }
            }
            append('"')
        }

        private fun canonicalFloatingPoint(value: String): String {
            val decimal = BigDecimal(value).stripTrailingZeros()
            if (decimal.signum() == 0) return if (value.startsWith("-")) "-0.0" else "0.0"
            val absolute = decimal.abs()
            if (absolute >= BigDecimal("0.0001") && absolute < BigDecimal("1e16")) {
                val fixed = decimal.toPlainString()
                return if (decimal.scale() <= 0) "$fixed.0" else fixed
            }

            val digits = absolute.unscaledValue().toString()
            val exponent = digits.length - decimal.scale() - 1
            val mantissa = if (digits.length == 1) digits else "${digits[0]}.${digits.substring(1)}"
            val sign = if (exponent >= 0) "+" else "-"
            val exponentDigits = kotlin.math.abs(exponent).toString().padStart(2, '0')
            val negative = if (decimal.signum() < 0) "-" else ""
            return "${negative}${mantissa}e${sign}${exponentDigits}"
        }

        private fun containsSecretKey(key: String): Boolean {
            val normalized = key.lowercase().filter { it in 'a'..'z' || it in '0'..'9' }
            return SECRET_KEY_PARTS.any(normalized::contains)
        }

        private fun freezeObject(value: Map<String, Any?>): Map<String, Any?> {
            val copy = value.mapValues { (_, item) -> freezeValue(item) }
            return Collections.unmodifiableMap(copy)
        }

        private fun freezeValue(value: Any?): Any? = when (value) {
            is Map<*, *> -> {
                val copy = value.entries.associate { (key, item) ->
                    require(key is String) { "JSON object keys must be strings" }
                    key to freezeValue(item)
                }
                Collections.unmodifiableMap(copy)
            }
            is List<*> -> Collections.unmodifiableList(value.map(::freezeValue))
            else -> value
        }

        private fun sha256(value: ByteArray): String {
            val digest = MessageDigest.getInstance("SHA-256").digest(value)
            val alphabet = "0123456789abcdef"
            return buildString(digest.size * 2) {
                digest.forEach { byte ->
                    val unsigned = byte.toInt() and 0xff
                    append(alphabet[unsigned ushr 4])
                    append(alphabet[unsigned and 0x0f])
                }
            }
        }
    }
}
