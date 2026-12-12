package com.glafira.mobile.sync

import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.nio.ByteBuffer
import java.nio.charset.CodingErrorAction
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.util.Locale

/**
 * Immutable Android outbox envelope. Payload bytes are canonical UTF-8 JSON so
 * the exact bytes and SHA-256 digest can be retried without reserialization.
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
    val deviceSequence: Long?,
    val createdAtEpochMillis: Long,
    val expiresAtEpochMillis: Long,
    val correlationId: String?,
    val causationId: String?
) {
    private val payloadBytes = payload.copyOf()

    /** Return a copy so callers cannot mutate the accepted envelope. */
    val payload: ByteArray
        get() = payloadBytes.copyOf()

    /** Core Lite currently accepts at most 64 KiB per journal payload. */
    val isCoreLiteJournalCompatible: Boolean
        get() = isCoreLiteJournalPayloadCompatible(payloadBytes.size)

    /** SHA-256 of the canonical immutable request fields used by Core Lite's journal. */
    internal fun coreRequestFingerprintSha256(): String? = coreRequestFingerprintSha256(this)

    /** SHA-256 of the exact canonical payload bytes, in lowercase hexadecimal. */
    val payloadHashSha256: String = sha256(payloadBytes)

    companion object {
        const val MAX_INLINE_PAYLOAD_BYTES: Int = 1024 * 1024
        const val MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES: Int = 64 * 1024
        const val IDEMPOTENCY_HORIZON_MILLIS: Long = 90L * 24L * 60L * 60L * 1000L

        /** Shared boundary predicate for the Core Lite journal payload limit. */
        internal fun isCoreLiteJournalPayloadCompatible(payloadSizeBytes: Int): Boolean {
            require(payloadSizeBytes >= 0) { "payload size must not be negative" }
            return payloadSizeBytes <= MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES
        }

        private val IDENTIFIER = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
        private val SECRET_KEY_PARTS = listOf(
            "password", "passwd", "secret", "token", "apikey", "privatekey",
            "credential", "authorization", "bearer", "recovery", "mnemonic",
            "seedphrase", "signingkey", "encryptionkey"
        )
        private val JWT = Regex("\\b[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\b")
        private val KNOWN_TOKEN_PREFIX = Regex(
            "(sk-|ghp_|gho_|ghs_|github_pat_|xox[baprs]-|AKIA)[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{30,}|ya29\\.[0-9A-Za-z_-]{10,}",
            RegexOption.IGNORE_CASE
        )
        private val AUTH_ASSIGNMENT = Regex(
            "\\b[\\w.-]*(?:password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|token)[\\w.-]*\\s*[:=]",
            RegexOption.IGNORE_CASE
        )
        private val AWS_SECRET_ASSIGNMENT = Regex(
            "\\bAWS[_-]?SECRET[_-]?ACCESS[_-]?KEY\\s*[:=]\\s*[A-Za-z0-9/+=]{32,}",
            RegexOption.IGNORE_CASE
        )
        private val BEARER_VALUE = Regex("\\bBearer\\s+[A-Za-z0-9._~-]{8,}", RegexOption.IGNORE_CASE)
        private val OPAQUE_TOKEN = Regex("(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{32,}(?![A-Za-z0-9_-])")
        private val LARGE_INTEGER = Regex("(?<![0-9A-Za-z_.])(-?(?:0|[1-9][0-9]*))(?![0-9A-Za-z_.])")
        private const val MAX_JSON_NESTING_DEPTH = 64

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
            deviceSequence: Long? = null,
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
            require(baseVersion == null || baseVersion >= 0L) {
                "baseVersion must be null or non-negative"
            }
            require(deviceSequence == null || deviceSequence > 0L) {
                "deviceSequence must be null or positive"
            }
            require(createdAtEpochMillis > 0L) { "createdAtEpochMillis must be positive" }
            require(expiresAtEpochMillis > createdAtEpochMillis) {
                "expiresAtEpochMillis must be after createdAtEpochMillis"
            }
            require(expiresAtEpochMillis - createdAtEpochMillis <= IDEMPOTENCY_HORIZON_MILLIS) {
                "expiry exceeds the 90-day idempotency horizon"
            }
            requireOptionalIdentifier("correlationId", correlationId)
            requireOptionalIdentifier("causationId", causationId)
            require(payload.isNotEmpty()) { "payload must not be empty" }
            require(payload.size <= MAX_INLINE_PAYLOAD_BYTES) {
                "payload exceeds the 1 MiB protocol limit"
            }

            // Snapshot before parsing so validation, hashing and storage use identical bytes.
            val payloadSnapshot = payload.copyOf()
            val canonical = canonicalPayload(payloadSnapshot, domain, operationType, schemaVersion)
            require(canonical.contentEquals(payloadSnapshot)) {
                "payload must be canonical UTF-8 JSON object bytes"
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
                payload = payloadSnapshot,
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

        private fun canonicalPayload(bytes: ByteArray, domain: String, operationType: String, schemaVersion: Int): ByteArray {
            val text = try {
                StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString()
            } catch (_: Exception) {
                throw IllegalArgumentException("payload must be valid UTF-8 JSON")
            }
            requireMaximumNestingDepth(text)
            // Current allowlisted payload values are strings only. Reject oversized
            // numeric tokens before any conversion can make them appear as strings.
            require(LARGE_INTEGER.findAll(maskJsonStringContents(text)).none {
                it.value.toLongOrNull() == null
            }) {
                "payload contains an unsupported large integer literal"
            }
            val parsed = try {
                val tokener = JSONTokener(text)
                val value = tokener.nextValue()
                require(tokener.nextClean().code == 0) {
                    "payload must contain exactly one JSON value"
                }
                value
            } catch (_: Exception) {
                throw IllegalArgumentException("payload must be valid canonical JSON")
            }
            require(parsed is JSONObject) { "payload must be a JSON object" }
            OperationPayloadSchema.validate(domain, operationType, schemaVersion, parsed)
            return canonicalObject(parsed, emptyMap()).toByteArray(StandardCharsets.UTF_8)
        }

        private fun maskJsonStringContents(text: String): String = buildString(text.length) {
            var inString = false
            var escaped = false
            text.forEach { character ->
                if (inString) {
                    append(' ')
                    if (escaped) escaped = false
                    else when (character) {
                        '\\' -> escaped = true
                        '"' -> inString = false
                    }
                } else if (character == '"') {
                    inString = true
                    append(' ')
                } else {
                    append(character)
                }
            }
        }

        private fun requireMaximumNestingDepth(text: String) {
            var depth = 0
            var inString = false
            var escaped = false
            for (character in text) {
                if (inString) {
                    if (escaped) escaped = false
                    else when (character) {
                        '\\' -> escaped = true
                        '"' -> inString = false
                    }
                } else {
                    require(character != '/' && character != '#') { "JSON comments and extensions are not permitted" }
                    when (character) {
                        '"' -> inString = true
                        '{', '[' -> {
                            depth += 1
                            require(depth <= MAX_JSON_NESTING_DEPTH) {
                                "payload JSON nesting exceeds the supported limit"
                            }
                        }
                        '}', ']' -> {
                            depth -= 1
                            require(depth >= 0) { "invalid JSON nesting" }
                        }
                    }
                }
            }
            require(!inString && depth == 0) { "invalid JSON structure" }
        }

        private fun compareUnicodeCodePoints(left: String, right: String): Int {
            var leftIndex = 0
            var rightIndex = 0
            while (leftIndex < left.length && rightIndex < right.length) {
                val leftPoint = left.codePointAt(leftIndex)
                val rightPoint = right.codePointAt(rightIndex)
                if (leftPoint != rightPoint) return leftPoint.compareTo(rightPoint)
                leftIndex += Character.charCount(leftPoint)
                rightIndex += Character.charCount(rightPoint)
            }
            return (left.length - leftIndex).compareTo(right.length - rightIndex)
        }

        private fun canonicalObject(value: JSONObject, largeIntegers: Map<String, String>): String {
            val keys = value.keys().asSequence().toList().sortedWith(Comparator(::compareUnicodeCodePoints))
            return keys.joinToString(prefix = "{", postfix = "}", separator = ",") { key ->
                require(!containsSecretKey(key) && !looksLikeCredential(key)) { "payload must not contain credential or secret fields" }
                val item = value.get(key)
                validatePayloadValue(item, largeIntegers)
                "${quoteJsonString(key)}:${canonicalValue(item, largeIntegers)}"
            }
        }
        private fun validatePayloadValue(value: Any?, largeIntegers: Map<String, String>) {
            when (value) {
                JSONObject.NULL, null, is Boolean, is Int, is Long, is Short, is Byte -> Unit
                is String -> if (value !in largeIntegers) {
                    require(!looksLikeCredential(value)) {
                        "payload must not contain credential-like values"
                    }
                }
                is Double -> require(value.isFinite()) { "JSON numbers must be finite" }
                is Float -> require(value.isFinite()) { "JSON numbers must be finite" }
                is JSONObject -> value.keys().forEach { key ->
                    require(!containsSecretKey(key) && !looksLikeCredential(key)) {
                        "payload must not contain credential or secret fields"
                    }
                    validatePayloadValue(value.get(key), largeIntegers)
                }
                is JSONArray -> for (index in 0 until value.length()) validatePayloadValue(value.get(index), largeIntegers)
                else -> throw IllegalArgumentException("payload contains a value not representable as JSON")
            }
        }

        private fun canonicalValue(value: Any?, largeIntegers: Map<String, String>): String = when (value) {
            JSONObject.NULL, null -> "null"
            is String -> largeIntegers[value] ?: quoteJsonString(value)
            is Boolean -> value.toString()
            is Byte, is Short, is Int, is Long -> value.toString()
            is Float -> canonicalFloatingPoint(value.toString())
            is Double -> canonicalFloatingPoint(value.toString())
            is JSONObject -> canonicalObject(value, largeIntegers)
            is JSONArray -> (0 until value.length()).joinToString(prefix = "[", postfix = "]", separator = ",") {
                canonicalValue(value.get(it), largeIntegers)
            }
            else -> throw IllegalArgumentException("payload contains a value not representable as JSON")
        }

        private fun containsSecretKey(key: String): Boolean {
            val normalized = key.lowercase(Locale.ROOT).filter { it in 'a'..'z' || it in '0'..'9' }
            return SECRET_KEY_PARTS.any(normalized::contains)
        }

        private fun looksLikeCredential(value: String): Boolean {
            val trimmed = value.trim()
            val embeddedOpaqueToken = OPAQUE_TOKEN.findAll(trimmed).any { match ->
                match.value.toSet().size >= 10
            }
            return trimmed.startsWith("-----BEGIN", ignoreCase = true) ||
                trimmed.contains("PRIVATE KEY-----", ignoreCase = true) ||
                BEARER_VALUE.containsMatchIn(trimmed) ||
                AUTH_ASSIGNMENT.containsMatchIn(trimmed) ||
                AWS_SECRET_ASSIGNMENT.containsMatchIn(trimmed) ||
                JWT.containsMatchIn(trimmed) ||
                KNOWN_TOKEN_PREFIX.containsMatchIn(trimmed) ||
                embeddedOpaqueToken
        }

        /** Match Python json.dumps(ensure_ascii=false) string escaping. */
        private fun quoteJsonString(value: String): String = buildString(value.length + 2) {
            append('"')
            value.forEach { character ->
                when (character) {
                    '"' -> append("\\\"")
                    '\\' -> append("\\\\")
                    '\b' -> append("\\b")
                    '\u000c' -> append("\\f")
                    '\n' -> append("\\n")
                    '\r' -> append("\\r")
                    '\t' -> append("\\t")
                    else -> if (character.code < 0x20) {
                        append("\\u")
                        append(character.code.toString(16).padStart(4, '0'))
                    } else {
                        append(character)
                    }
                }
            }
            append('"')
        }

        private fun canonicalFloatingPoint(value: String): String {
            if (value == "4.9E-324" || value == "4.9e-324") return "5e-324"
            if (value == "-4.9E-324" || value == "-4.9e-324") return "-5e-324"
            val decimal = java.math.BigDecimal(value).stripTrailingZeros()
            if (decimal.signum() == 0) return if (value.startsWith("-")) "-0.0" else "0.0"
            val absolute = decimal.abs()
            if (absolute >= java.math.BigDecimal("0.0001") && absolute < java.math.BigDecimal("1e16")) {
                val fixed = decimal.toPlainString()
                return if (decimal.scale() <= 0) "$fixed.0" else fixed
            }
            val digits = absolute.unscaledValue().toString()
            val exponent = digits.length - decimal.scale() - 1
            val mantissa = if (digits.length == 1) digits else "${digits[0]}.${digits.substring(1)}"
            val sign = if (exponent >= 0) "+" else "-"
            val exponentDigits = kotlin.math.abs(exponent).toString().padStart(2, '0')
            val negative = if (decimal.signum() < 0) "-" else ""
            return "$negative$mantissa" + "e$sign$exponentDigits"
        }

        internal fun coreRequestFingerprintSha256(operation: OutboxOperation): String? {
            val baseVersion = operation.baseVersion ?: return null
            val deviceSequence = operation.deviceSequence ?: return null
            val canonical = buildString {
                append('{')
                append("\"aggregate_id\":").append(quoteJsonString(operation.aggregateId)).append(',')
                append("\"base_version\":").append(baseVersion).append(',')
                append("\"causal_parent_id\":").append(operation.causationId?.let(::quoteJsonString) ?: "null").append(',')
                append("\"device_id\":").append(quoteJsonString(operation.deviceId)).append(',')
                append("\"device_sequence\":").append(deviceSequence).append(',')
                append("\"domain\":").append(quoteJsonString(operation.domain)).append(',')
                append("\"idempotency_key\":").append(quoteJsonString(operation.idempotencyKey)).append(',')
                append("\"operation_id\":").append(quoteJsonString(operation.operationId)).append(',')
                append("\"operation_type\":").append(quoteJsonString(operation.operationType)).append(',')
                append("\"owner_id\":").append(quoteJsonString(operation.ownerId)).append(',')
                append("\"payload\":").append(String(operation.payloadBytes, StandardCharsets.UTF_8)).append(',')
                append("\"schema_version\":").append(operation.schemaVersion)
                append('}')
            }
            return sha256(canonical.toByteArray(StandardCharsets.UTF_8))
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
