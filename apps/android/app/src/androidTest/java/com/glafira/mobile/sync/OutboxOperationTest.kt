package com.glafira.mobile.sync

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.nio.charset.StandardCharsets

class OutboxOperationTest {
    private val createdAt = 1_700_000_000_000L

    private fun operation(
        payload: ByteArray = """{"title":"hello"}""".toByteArray(StandardCharsets.UTF_8),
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
        domain = "tasks",
        aggregateId = "task-001",
        operationType = "task.create",
        schemaVersion = 1,
        payload = payload,
        baseVersion = baseVersion,
        deviceSequence = deviceSequence,
        createdAtEpochMillis = createdAt,
        expiresAtEpochMillis = expiresAt
    )


    @Test
    fun outboxEnvelopeRejectsPrivateNotesBeforePersistence() {
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = "private-note-op",
                idempotencyKey = "private-note-idem",
                ownerId = "owner-001",
                deviceId = "device-001",
                sessionId = "session-001",
                domain = "notes",
                aggregateId = "note-001",
                operationType = "note.create",
                schemaVersion = 1,
                payload = """{"text":"private draft"}""".toByteArray(StandardCharsets.UTF_8),
                createdAtEpochMillis = createdAt,
                expiresAtEpochMillis = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS
            )
        }
    }

    @Test
    fun computesSha256ForExactCanonicalPayloadBytes() {
        val bytes = """{"title":"hello"}""".toByteArray(StandardCharsets.UTF_8)
        val first = operation(bytes)
        val second = operation(bytes.copyOf())

        assertEquals(
            "cf6c63ce25116b04e3b776a2957606e18d8ac798dde21e3ec30882ac2dfbe0cb",
            first.payloadHashSha256
        )
        assertEquals(first.payloadHashSha256, second.payloadHashSha256)
        assertArrayEquals(bytes, first.payload)
    }

    @Test
    fun coreRequestFingerprintMatchesTheServerCanonicalFingerprintVector() {
        val operation = OutboxOperation.create(
            operationId = "sync-op-001",
            idempotencyKey = "sync-idem-001",
            ownerId = "owner-001",
            deviceId = "device-0123456789ABCDEF",
            sessionId = "session-001",
            domain = "tasks",
            aggregateId = "task-001",
            operationType = "task.create",
            schemaVersion = 1,
            payload = """{"title":"hello"}""".toByteArray(StandardCharsets.UTF_8),
            baseVersion = 0L,
            deviceSequence = 1L,
            createdAtEpochMillis = createdAt,
            expiresAtEpochMillis = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
        )
        assertEquals(
            "6531b6352cb8c4ea41233f320315d7e3dc4cace14799875f06d671501990297f",
            operation.coreRequestFingerprintSha256(),
        )
    }

    @Test
    fun payloadIsDefensivelyCopiedOnInputAndOutput() {
        val source = """{"title":"before"}""".toByteArray(StandardCharsets.UTF_8)
        val accepted = operation(source)
        source[10] = 'X'.code.toByte()

        val firstRead = accepted.payload
        assertArrayEquals("""{"title":"before"}""".toByteArray(StandardCharsets.UTF_8), firstRead)
        firstRead[10] = 'Y'.code.toByte()
        assertArrayEquals("""{"title":"before"}""".toByteArray(StandardCharsets.UTF_8), accepted.payload)
    }

    @Test
    fun rejectsOversizedTypedTextEvenWhenBelowTheInlineEnvelopeLimit() {
        val oversized = """{"title":"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"}"""
            .toByteArray(StandardCharsets.UTF_8)
        assertThrows(IllegalArgumentException::class.java) { operation(oversized) }
    }

    @Test
    fun validTypedOperationReportsCoreLiteJournalCompatibility() {
        val accepted = operation()
        assertEquals(true, accepted.isCoreLiteJournalCompatible)
    }

    @Test
    fun canonicalJsonPreservesUnicodeAndEscapesControlCharacters() {
        val bytes = """{"labels":["a/b"],"title":"Ж\na/b"}"""
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(bytes, operation(bytes).payload)
    }

    @Test
    fun canonicalJsonUsesDeterministicAllowlistedFieldOrdering() {
        val payload = """{"labels":[],"title":"ordered"}"""
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(payload, operation(payload).payload)
    }

    @Test
    fun preservesLongNumericTextWithoutReserializingItsContents() {
        val numericText = """{"title":"99999999999999999999999999999"}"""
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(numericText, operation(numericText).payload)
    }

    @Test
    fun rejectsEmptyMalformedNonObjectAndNonCanonicalPayloads() {
        assertThrows(IllegalArgumentException::class.java) { operation(byteArrayOf()) }
        assertThrows(Exception::class.java) { operation("not-json".toByteArray()) }
        assertThrows(IllegalArgumentException::class.java) { operation("[1,2]".toByteArray()) }
        assertThrows(IllegalArgumentException::class.java) { operation("""{ "title":"hello"}""".toByteArray()) }
    }

    @Test
    fun limitsNestingAndSanitizesMalformedJsonErrors() {
        val tooDeep = """{"value":""" + "[".repeat(65) + "0" + "]".repeat(65) + "}"
        assertThrows(IllegalArgumentException::class.java) {
            operation(tooDeep.toByteArray(StandardCharsets.UTF_8))
        }

        val malformed = """{"title":"sensitive-value"""
        val error = assertThrows(IllegalArgumentException::class.java) {
            operation(malformed.toByteArray(StandardCharsets.UTF_8))
        }
        assertEquals(false, error.message?.contains("sensitive-value") ?: false)
    }

    @Test
    fun rejectsNumericFieldsOutsideTypedTaskSchema() {
        val payload = """{"title":5e-324}""".toByteArray(StandardCharsets.UTF_8)
        assertThrows(IllegalArgumentException::class.java) { operation(payload) }
    }

    @Test
    fun rejectsOversizedIntegerTokensInStringOnlySchemaFields() {
        val oversizedInteger = "92233720368547758081234567890"
        val titlePayload = ("""{"title":""" + oversizedInteger + "}").toByteArray(StandardCharsets.UTF_8)
        val labelPayload = ("""{"labels":[""" + oversizedInteger + "]}").toByteArray(StandardCharsets.UTF_8)

        assertThrows(IllegalArgumentException::class.java) { operation(titlePayload) }
        assertThrows(IllegalArgumentException::class.java) { operation(labelPayload) }
    }

    @Test
    fun rejectsUuidShapedValuesAndCredentialLikePropertyNames() {
        val uuidPayload = """{"title":"Public reference 123e4567-e89b-12d3-a456-426614174000"}"""
            .toByteArray(StandardCharsets.UTF_8)
        assertThrows(IllegalArgumentException::class.java) { operation(uuidPayload) }

        val credentialKeys = listOf(
            """{"Bearer abcdefghijklmnop":"value"}""",
            """{"ghp_1234567890abcdefghijk":"value"}""",
            """{"0123456789abcdef0123456789abcdef":"value"}"""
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
        val payload = """{"title":"xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"}"""
            .toByteArray(StandardCharsets.UTF_8)
        assertArrayEquals(payload, operation(payload).payload)
    }

    @Test
    fun rejectsSecretFieldsAndRecognizableAuthMaterial() {
        assertThrows(IllegalArgumentException::class.java) {
            operation("""{"api_key":"do-not-store"}""".toByteArray())
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation("""{"profile":{"refreshToken":"do-not-store"}}""".toByteArray())
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation("""{"title":"Bearer abcdefghijklmnop"}""".toByteArray())
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation("""{"title":"-----BEGIN PRIVATE KEY-----"}""".toByteArray())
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
                operation(("{\"title\":\"" + value + "\"}").toByteArray())
            }
        }
    }

    @Test
    fun rejectsInvalidIdentifiersSchemaVersionAndExpiry() {
        assertThrows(IllegalArgumentException::class.java) { operation(operationId = "bad/id") }
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = "op", idempotencyKey = "idem", ownerId = "owner",
                deviceId = "device", sessionId = "session", domain = "tasks",
                aggregateId = "task", operationType = "task.create", schemaVersion = 0,
                payload = """{"title":"x"}""".toByteArray(), expiresAtEpochMillis = createdAt + 1,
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
            deviceId = "device", sessionId = "session", domain = "tasks",
            aggregateId = "task", operationType = "task.create", schemaVersion = 1,
            payload = """{"title":"x"}""".toByteArray(), baseVersion = 42L,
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
