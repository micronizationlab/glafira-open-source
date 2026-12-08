package com.glafira.mobile.sync

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.nio.charset.StandardCharsets

class OutboxOperationTest {
    private val createdAt = 1_700_000_000_000L

    private fun operation(
        payload: ByteArray = "{\"text\":\"hello\"}".toByteArray(StandardCharsets.UTF_8),
        baseVersion: Long? = null,
        deviceSequence: Long? = null,
        expiresAt: Long = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
        operationId: String = "op-001"
    ): OutboxOperation = OutboxOperation.create(
        operationId = operationId,
        idempotencyKey = "idem-001",
        ownerId = "owner-001",
        deviceId = "device-001",
        sessionId = "session-001",
        domain = "notes",
        aggregateId = "note-001",
        operationType = "note.create",
        schemaVersion = 1,
        payload = payload,
        baseVersion = baseVersion,
        deviceSequence = deviceSequence,
        createdAtEpochMillis = createdAt,
        expiresAtEpochMillis = expiresAt
    )

    @Test
    fun computesSha256ForExactCanonicalPayloadBytes() {
        val bytes = "{\"text\":\"hello\"}".toByteArray(StandardCharsets.UTF_8)
        val first = operation(bytes)
        val second = operation(bytes.copyOf())

        assertEquals(
            "cbbbdcd27692344de5dbab3abcaba413fb0f45307267de7081401576df1cb176",
            first.payloadHashSha256
        )
        assertEquals(first.payloadHashSha256, second.payloadHashSha256)
        assertArrayEquals(bytes, first.payload)
    }

    @Test
    fun payloadIsDefensivelyCopiedOnInputAndOutput() {
        val source = "{\"text\":\"before\"}".toByteArray(StandardCharsets.UTF_8)
        val accepted = operation(source)
        source[10] = 'X'.code.toByte()

        val firstRead = accepted.payload
        assertArrayEquals("{\"text\":\"before\"}".toByteArray(StandardCharsets.UTF_8), firstRead)
        firstRead[10] = 'Y'.code.toByte()
        assertArrayEquals("{\"text\":\"before\"}".toByteArray(StandardCharsets.UTF_8), accepted.payload)
    }

    @Test
    fun acceptsExactOneMebibytePayloadAndRejectsLargerPayload() {
        val exact = ("{\"text\":\"" + "x".repeat(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES - 11) + "\"}").toByteArray(StandardCharsets.UTF_8)
        assertEquals(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES, operation(exact).payload.size)

        val oversized = ("{\"text\":\"" + "x".repeat(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES - 10) + "\"}").toByteArray(StandardCharsets.UTF_8)
        assertThrows(IllegalArgumentException::class.java) { operation(oversized) }
    }

    @Test
    fun oneMebibyteOutboxEnvelopeReportsCoreLiteJournalSizeBoundary() {
        val withinCoreLimit = ("{\"text\":\"" + "x".repeat(OutboxOperation.MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES - 11) + "\"}").toByteArray(StandardCharsets.UTF_8)
        assertEquals(true, operation(withinCoreLimit).isCoreLiteJournalCompatible)

        val aboveCoreLimit = ("{\"text\":\"" + "x".repeat(OutboxOperation.MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES - 10) + "\"}").toByteArray(StandardCharsets.UTF_8)
        val acceptedForOutbox = operation(aboveCoreLimit)
        assertEquals(false, acceptedForOutbox.isCoreLiteJournalCompatible)
        assertArrayEquals(aboveCoreLimit, acceptedForOutbox.payload)
    }

    @Test
    fun canonicalJsonPreservesUnicodeAndEscapesControlCharacters() {
        val bytes = "{\"labels\":[\"a/b\"],\"text\":\"Ж\\na/b \\\"y\"\"}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(bytes, operation(bytes).payload)
    }

    @Test
    fun canonicalJsonUsesDeterministicAllowlistedFieldOrdering() {
        val payload = "{\"labels\":[],\"text\":\"ordered\"}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(payload, operation(payload).payload)
    }

    @Test
    fun preservesLongNumericTextWithoutReserializingItsContents() {
        val numericText = "{\"text\":\"92233720368547758081234567890\"}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(numericText, operation(numericText).payload)
    }
    @Test
    fun rejectsEmptyMalformedNonObjectAndNonCanonicalPayloads() {
        assertThrows(IllegalArgumentException::class.java) { operation(byteArrayOf()) }
        assertThrows(Exception::class.java) { operation("not-json".toByteArray()) }
        assertThrows(IllegalArgumentException::class.java) { operation("[1,2]".toByteArray()) }
        assertThrows(IllegalArgumentException::class.java) { operation("{ \"text\":\"hello\"}".toByteArray()) }
    }


    @Test
    fun canonicalJsonUsesUnicodeCodePointOrdering() {
        val bmpKey = "\uE000"
        val supplementaryKey = String(Character.toChars(0x10000))
        val payload = "{\"$bmpKey\":\"bmp\",\"$supplementaryKey\":\"supplementary\"}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(payload, operation(payload).payload)
    }

    @Test
    fun preservesLargeIntegerLiteralsWithoutDoubleRounding() {
        val payload = "{\"n\":92233720368547758081234567890}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(payload, operation(payload).payload)

        val numericText = "{\"text\":\"92233720368547758081234567890\"}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(numericText, operation(numericText).payload)
    }

    @Test
    fun limitsNestingAndSanitizesMalformedJsonErrors() {
        val tooDeep = "{\"value\":" + "[".repeat(65) +
            "0" + "]".repeat(65) + "}"
        assertThrows(IllegalArgumentException::class.java) {
            operation(tooDeep.toByteArray(StandardCharsets.UTF_8))
        }

        val malformed = "{\"text\":\"sensitive-value"
        val error = assertThrows(IllegalArgumentException::class.java) {
            operation(malformed.toByteArray(StandardCharsets.UTF_8))
        }
        assertEquals(false, error.message?.contains("sensitive-value") ?: false)
    }

    @Test
    fun rejectsNumericFieldsOutsideTypedNoteSchema() {
        val payload = "{\"n\":5e-324}".toByteArray(StandardCharsets.UTF_8)
        assertThrows(IllegalArgumentException::class.java) { operation(payload) }
    }
    @Test
    fun acceptsPublicUuidValuesButRejectsCredentialLikePropertyNames() {
        val uuidPayload = "{\"text\":\"Public reference 123e4567-e89b-12d3-a456-426614174000\"}"
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(uuidPayload, operation(uuidPayload).payload)

        val credentialKeys = listOf(
            "{\"Bearer abcdefghijklmnop\":\"value\"}",
            "{\"ghp_1234567890abcdefghijk\":\"value\"}",
            "{\"0123456789abcdef0123456789abcdef\":\"value\"}"
        )
        credentialKeys.forEach { value ->
            assertThrows(IllegalArgumentException::class.java) {
                operation(value.toByteArray(StandardCharsets.UTF_8))
            }
        }
    }

    @Test
    fun rejectsCommentBasedDepthCounterEvasionBeforeParsing() {
        val malformed = "{ /* " + "]".repeat(100) + " */ \"value\":" +
            "[".repeat(65) + "0" + "]".repeat(65) + "}"
        assertThrows(IllegalArgumentException::class.java) {
            operation(malformed.toByteArray(StandardCharsets.UTF_8))
        }

        val hashComment = "{ # " + "]".repeat(100) + "\n\"value\":" +
            "[".repeat(65) + "0" + "]".repeat(65) + "}"
        assertThrows(IllegalArgumentException::class.java) {
            operation(hashComment.toByteArray(StandardCharsets.UTF_8))
        }
    }

    @Test
    fun ordinaryLongRepeatedTextIsNotClassifiedAsOpaqueCredential() {
        val payload = ("{\"text\":\"" + "x".repeat(40) + "\"}")
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(payload, operation(payload).payload)
    }

    @Test
    fun rejectsSecretFieldsAndRecognizableAuthMaterial() {
        assertThrows(IllegalArgumentException::class.java) {
            operation("{\"api_key\":\"do-not-store\"}".toByteArray())
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation("{\"profile\":{\"refreshToken\":\"do-not-store\"}}".toByteArray())
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation("{\"text\":\"Bearer abcdefghijklmnop\"}".toByteArray())
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation("{\"text\":\"-----BEGIN PRIVATE KEY-----\"}".toByteArray())
        }
        listOf(
            "authorization: Bearer abcdefghijklmnop",
            "client_secret=abc123",
            "token=abc123",
            "AWS_SECRET_ACCESS_KEY=" + "A".repeat(40),
            "AIza" + "A".repeat(35),
            "ghs_" + "A".repeat(40),
            "ya29." + "A".repeat(30),
            "copied JWT: abcdefgh.ijklmnop.qrstuvwx in prose",
            "prefix 0123456789abcdef0123456789abcdef suffix"
        ).forEach { value ->
            assertThrows(IllegalArgumentException::class.java) {
                operation(("{\"text\":\"" + value + "\"}").toByteArray())
            }
        }
    }

    @Test
    fun rejectsInvalidIdentifiersSchemaVersionAndExpiry() {
        assertThrows(IllegalArgumentException::class.java) { operation(operationId = "bad/id") }
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = "op", idempotencyKey = "idem", ownerId = "owner",
                deviceId = "device", sessionId = "session", domain = "notes",
                aggregateId = "note", operationType = "note.create", schemaVersion = 0,
                payload = "{\"text\":\"x\"}".toByteArray(), expiresAtEpochMillis = createdAt + 1,
                createdAtEpochMillis = createdAt
            )
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation(expiresAt = createdAt)
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation(expiresAt = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS + 1)
        }
    }

    @Test
    fun optionalBaseVersionAndCausalMetadataArePreserved() {
        val defaulted = operation()
        assertEquals(null, defaulted.baseVersion)
        assertEquals(null, defaulted.deviceSequence)

        val explicit = OutboxOperation.create(
            operationId = "op", idempotencyKey = "idem", ownerId = "owner",
            deviceId = "device", sessionId = "session", domain = "notes",
            aggregateId = "note", operationType = "note.create", schemaVersion = 1,
            payload = "{\"text\":\"x\"}".toByteArray(), baseVersion = 42L,
            deviceSequence = 7L, createdAtEpochMillis = createdAt,
            expiresAtEpochMillis = createdAt + 1000L,
            correlationId = "corr-001", causationId = "cause-001"
        )
        assertEquals(42L, explicit.baseVersion)
        assertEquals(7L, explicit.deviceSequence)
        assertEquals("corr-001", explicit.correlationId)
        assertEquals("cause-001", explicit.causationId)
    }
}
