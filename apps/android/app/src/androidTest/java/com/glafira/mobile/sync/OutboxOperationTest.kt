package com.glafira.mobile.sync

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class OutboxOperationTest {
    private val createdAt = 1_700_000_000_000L

    private fun operation(
        payload: Map<String, Any?> = mapOf("body" to "hello"),
        baseVersion: Long = 0L,
        deviceSequence: Long = 1L,
        expiresAt: Long = createdAt + 90L * 24L * 60L * 60L * 1000L,
        operationId: String = "op-001"
    ): OutboxOperation = OutboxOperation.create(
        operationId = operationId,
        idempotencyKey = "idem-001",
        ownerId = "owner-001",
        deviceId = "device-001",
        sessionId = "session-001",
        domain = "notes",
        aggregateId = "note-001",
        operationType = "note.updated",
        schemaVersion = 1,
        payload = payload,
        baseVersion = baseVersion,
        deviceSequence = deviceSequence,
        createdAtEpochMillis = createdAt,
        expiresAtEpochMillis = expiresAt
    )

    @Test
    fun canonicalJsonAndDigestAreStableRegardlessOfMapInsertionOrder() {
        val first = operation(linkedMapOf("z" to 2, "a" to "hello"))
        val second = operation(linkedMapOf("a" to "hello", "z" to 2))

        assertEquals("{\"a\":\"hello\",\"z\":2}", first.payloadJson)
        assertEquals(first.payloadHashSha256, second.payloadHashSha256)
        assertEquals(
            "b47beaa8bceb9f366200df6ac3ac43f4468ccc534a9edca9d8111134d7330b50",
            first.payloadHashSha256
        )
    }

    @Test
    fun floatingPointJsonUsesPythonCompatibleNumberNotation() {
        val value = operation(
            linkedMapOf(
                "smallFixed" to 0.0001,
                "positiveZero" to 0.0,
                "negativeZero" to -0.0,
                "smallExponent" to 0.00001,
                "largeExponent" to 1.0e16,
                "largeFixed" to 1.0e15,
                "integerValuedFloat" to 1.0,
                "negativeExponent" to -2.5e-7
            )
        )

        assertEquals(
            "{\"integerValuedFloat\":1.0,\"largeExponent\":1e+16,\"largeFixed\":1000000000000000.0,\"negativeExponent\":-2.5e-07,\"negativeZero\":-0.0,\"positiveZero\":0.0,\"smallExponent\":1e-05,\"smallFixed\":0.0001}",
            value.payloadJson
        )
    }

    @Test
    fun stringEscapingMatchesCoreLiteWithoutEscapingSlashOrUnicode() {
        val value = operation(
            linkedMapOf(
                "label" to "Ж",
                "line" to "a\nb",
                "path" to "a/b",
                "quote" to "x\"y"
            )
        )

        assertEquals(
            "{\"label\":\"Ж\",\"line\":\"a\\nb\",\"path\":\"a/b\",\"quote\":\"x\\\"y\"}",
            value.payloadJson
        )
    }

    @Test
    fun payloadIsDefensivelyCopiedAndNestedCollectionsAreImmutable() {
        val nested = mutableListOf<Any?>("before")
        val source = mutableMapOf<String, Any?>("items" to nested)
        val operation = operation(source)
        nested[0] = "after"
        source["new"] = true

        assertEquals(listOf("before"), operation.payload["items"])
        assertEquals(setOf("items"), operation.payload.keys)
        assertThrows(UnsupportedOperationException::class.java) {
            (operation.payload["items"] as MutableList<Any?>).add("mutated")
        }
    }

    @Test
    fun acceptsExactSixtyFourKibibytePayloadAndRejectsLargerPayload() {
        val exact = mapOf("value" to "x".repeat(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES - 12))
        assertEquals(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES, operation(exact).payloadJson.toByteArray().size)

        val oversized = mapOf("value" to "x".repeat(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES))
        assertThrows(IllegalArgumentException::class.java) { operation(oversized) }
    }

    @Test
    fun rejectsSecretBearingFieldsAtAnyDepth() {
        assertThrows(IllegalArgumentException::class.java) {
            operation(mapOf("profile" to mapOf("api_key" to "do-not-store")))
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation(mapOf("safe" to listOf(mapOf("refreshToken" to "do-not-store"))))
        }
    }

    @Test
    fun rejectsInvalidIdentifiersAndVersions() {
        assertThrows(IllegalArgumentException::class.java) { operation(operationId = "bad/id") }
        assertThrows(IllegalArgumentException::class.java) { operation(baseVersion = -1L) }
        assertThrows(IllegalArgumentException::class.java) { operation(deviceSequence = 0L) }
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = "op", idempotencyKey = "idem", ownerId = "owner",
                deviceId = "device", sessionId = "session", domain = "notes",
                aggregateId = "note", operationType = "note.updated", schemaVersion = 1,
                payload = mapOf("body" to "x"), baseVersion = 0L, deviceSequence = 1L,
                createdAtEpochMillis = createdAt, expiresAtEpochMillis = createdAt + 1L,
                correlationId = "bad/id"
            )
        }
    }

    @Test
    fun expiryCannotExceedNinetyDayIdempotencyHorizon() {
        assertThrows(IllegalArgumentException::class.java) {
            operation(expiresAt = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS + 1L)
        }
    }

    @Test
    fun retainsCausalMetadataAndOrderingMetadata() {
        val value = OutboxOperation.create(
            operationId = "op", idempotencyKey = "idem", ownerId = "owner",
            deviceId = "device", sessionId = "session", domain = "notes",
            aggregateId = "note", operationType = "note.updated", schemaVersion = 1,
            payload = mapOf("body" to "x"), baseVersion = 42L, deviceSequence = 7L,
            createdAtEpochMillis = createdAt, expiresAtEpochMillis = createdAt + 1000L,
            correlationId = "corr-001", causationId = "cause-001"
        )

        assertEquals(42L, value.baseVersion)
        assertEquals(7L, value.deviceSequence)
        assertEquals("corr-001", value.correlationId)
        assertEquals("cause-001", value.causationId)
        assertEquals(createdAt, value.createdAtEpochMillis)
    }
}
