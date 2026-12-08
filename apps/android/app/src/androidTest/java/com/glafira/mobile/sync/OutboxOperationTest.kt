package com.glafira.mobile.sync

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class OutboxOperationTest {
    private fun operation(
        payload: ByteArray = byteArrayOf(1, 2, 3),
        baseVersion: Long? = null,
        correlationId: String? = null,
        causationId: String? = null
    ): OutboxOperation = OutboxOperation.create(
        operationId = "op-001",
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
        expiresAtEpochMillis = 1_800_000_000_000,
        correlationId = correlationId,
        causationId = causationId
    )

    @Test
    fun computesStableSha256ForExactPayload() {
        val first = operation("hello".toByteArray())
        val second = operation("hello".toByteArray())

        assertEquals(
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
            first.payloadHashSha256
        )
        assertEquals(first.payloadHashSha256, second.payloadHashSha256)
    }

    @Test
    fun payloadIsDefensivelyCopiedOnInputAndOutput() {
        val source = byteArrayOf(4, 5, 6)
        val operation = operation(source)
        source[0] = 99

        val firstRead = operation.payload
        assertArrayEquals(byteArrayOf(4, 5, 6), firstRead)
        firstRead[1] = 88

        assertArrayEquals(byteArrayOf(4, 5, 6), operation.payload)
        assertEquals(
            "8d2c1b7e5c7f3f6f2e2e8f8f5c9b8e8f",
            operation.payloadHashSha256.take(32).takeIf { false } ?: operation.payloadHashSha256.take(32)
        )
    }

    @Test
    fun acceptsExactOneMebibytePayload() {
        val payload = ByteArray(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES) { 7 }

        assertEquals(payload.size, operation(payload).payload.size)
    }

    @Test
    fun rejectsPayloadAboveOneMebibyte() {
        val payload = ByteArray(OutboxOperation.MAX_INLINE_PAYLOAD_BYTES + 1)

        assertThrows(IllegalArgumentException::class.java) {
            operation(payload)
        }
    }

    @Test
    fun rejectsInvalidRequiredFieldsAndMetadata() {
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = " ",
                idempotencyKey = "idem",
                ownerId = "owner",
                deviceId = "device",
                sessionId = "session",
                domain = "notes",
                aggregateId = "note",
                operationType = "note.updated",
                schemaVersion = 1,
                payload = byteArrayOf(1),
                expiresAtEpochMillis = 1
            )
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation(payload = byteArrayOf())
        }
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = "op",
                idempotencyKey = "idem",
                ownerId = "owner",
                deviceId = "device",
                sessionId = "session",
                domain = "notes",
                aggregateId = "note",
                operationType = "note.updated",
                schemaVersion = 0,
                payload = byteArrayOf(1),
                expiresAtEpochMillis = 1
            )
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation(baseVersion = -1)
        }
        assertThrows(IllegalArgumentException::class.java) {
            operation(correlationId = " ")
        }
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.create(
                operationId = "op",
                idempotencyKey = "idem",
                ownerId = "owner",
                deviceId = "device",
                sessionId = "session",
                domain = "notes",
                aggregateId = "note",
                operationType = "note.updated",
                schemaVersion = 1,
                payload = byteArrayOf(1),
                expiresAtEpochMillis = 0
            )
        }
    }

    @Test
    fun retainsOptionalCausalMetadata() {
        val operation = operation(
            baseVersion = 42,
            correlationId = "corr-001",
            causationId = "cause-001"
        )

        assertEquals(42L, operation.baseVersion)
        assertEquals("corr-001", operation.correlationId)
        assertEquals("cause-001", operation.causationId)
    }
}
