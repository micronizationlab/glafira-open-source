package com.glafira.mobile.sync

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.URL
import java.nio.charset.StandardCharsets
import java.security.Principal
import java.security.cert.Certificate
import javax.net.ssl.HttpsURLConnection

class BridgeOperationClientTest {
    private val operation = OutboxOperation.create(
        operationId = "sync-op-001",
        idempotencyKey = "sync-idem-001",
        ownerId = "owner-001",
        deviceId = "device-001",
        sessionId = "session-001",
        domain = "tasks",
        aggregateId = "task-001",
        operationType = "task.create",
        schemaVersion = 1,
        payload = """{"title":"hello"}""".toByteArray(StandardCharsets.UTF_8),
        baseVersion = 0L,
        deviceSequence = 1L,
        createdAtEpochMillis = 1_700_000_000_000L,
        expiresAtEpochMillis = 1_700_000_000_000L + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
    )

    private class FakeTokenProvider : DeviceSessionTokenProvider {
        var invalidations = 0
        override fun accessToken(): String = "session-token-for-tests"
        override fun invalidate() { invalidations += 1 }
    }

    private class FakeConnection(url: URL, private val status: Int, private val body: ByteArray = ByteArray(0)) : HttpsURLConnection(url) {
        override fun connect() = Unit
        override fun disconnect() = Unit
        override fun usingProxy(): Boolean = false
        override fun getResponseCode(): Int = status
        override fun getErrorStream() = ByteArrayInputStream(ByteArray(0))
        override fun getInputStream() = ByteArrayInputStream(body)
        override fun getOutputStream() = ByteArrayOutputStream()
        override fun getCipherSuite(): String = "TLS_AES_128_GCM_SHA256"
        override fun getLocalCertificates(): Array<Certificate>? = null
        override fun getServerCertificates(): Array<Certificate> = emptyArray()
        override fun getPeerPrincipal(): Principal = Principal { "CN=bridge" }
        override fun getLocalPrincipal(): Principal? = null
    }

    private fun client(status: Int, provider: FakeTokenProvider, body: String = "") = BridgeOperationClient(
        endpoint = "https://192.168.1.20:9443",
        certificateSha256 = "sha256:" + "ab".repeat(32),
        accessTokenProvider = provider,
        connectionFactory = { url -> FakeConnection(url, status, body.toByteArray(StandardCharsets.UTF_8)) },
    )

    @Test
    fun authoritativeUnauthorizedResponseInvalidatesCachedDeviceSession() {
        val provider = FakeTokenProvider()
        val client = client(401, provider)
        try {
            client.lookup(operation)
            throw AssertionError("Expected an unauthorized transport response")
        } catch (error: OperationTransportException) {
            assertEquals(401, error.httpStatus)
        }
        assertEquals(1, provider.invalidations)
    }

    @Test
    fun authoritativeForbiddenResponseInvalidatesCachedDeviceSession() {
        val provider = FakeTokenProvider()
        val client = client(403, provider)
        try {
            client.submit(operation)
            throw AssertionError("Expected a forbidden transport response")
        } catch (error: OperationTransportException) {
            assertEquals(403, error.httpStatus)
        }
        assertEquals(1, provider.invalidations)
    }

    @Test
    fun receiptWithMatchingImmutableFingerprintIsAccepted() {
        val provider = FakeTokenProvider()
        val fingerprint = operation.coreRequestFingerprintSha256()
        val body = """{"operation_id":"sync-op-001","idempotency_key":"sync-idem-001","request_fingerprint":"$fingerprint","status":"applied","committed_at":"2026-12-11T00:00:00Z","failure_code":null}"""
        val receipt = client(200, provider, body).lookup(operation)
        assertEquals(fingerprint, receipt?.requestFingerprintSha256)
        assertEquals("applied", receipt?.status)
    }

    @Test
    fun receiptWithOldOrMismatchedFingerprintIsRejected() {
        val provider = FakeTokenProvider()
        val body = """{"operation_id":"sync-op-001","idempotency_key":"sync-idem-001","request_fingerprint":"0000000000000000000000000000000000000000000000000000000000000000","status":"applied","committed_at":"2026-12-11T00:00:00Z","failure_code":null}"""
        assertThrows(OperationTransportException::class.java) {
            client(200, provider, body).lookup(operation)
        }
    }

    @Test
    fun missingReceiptDoesNotInvalidateSession() {
        val provider = FakeTokenProvider()
        val client = client(404, provider)
        assertNull(client.lookup(operation))
        assertEquals(0, provider.invalidations)
    }
}
