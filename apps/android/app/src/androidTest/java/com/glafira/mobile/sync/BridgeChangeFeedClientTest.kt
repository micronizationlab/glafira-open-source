package com.glafira.mobile.sync

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.net.URL
import java.nio.charset.StandardCharsets
import java.security.Principal
import java.security.cert.Certificate
import javax.net.ssl.HttpsURLConnection

class BridgeChangeFeedClientTest {
    private class FakeTokenProvider : DeviceSessionTokenProvider {
        var invalidations = 0
        override fun accessToken(): String = "session-token-for-tests"
        override fun invalidate() { invalidations += 1 }
    }

    private class FakeConnection(
        url: URL,
        private val status: Int,
        private val body: String,
        private val headers: Map<String, String> = emptyMap(),
    ) : HttpsURLConnection(url) {
        override fun connect() = Unit
        override fun disconnect() = Unit
        override fun usingProxy(): Boolean = false
        override fun getResponseCode(): Int = status
        override fun getHeaderField(name: String): String? =
            headers.entries.firstOrNull { it.key.equals(name, ignoreCase = true) }?.value
        override fun getInputStream() = ByteArrayInputStream(body.toByteArray(StandardCharsets.UTF_8))
        override fun getErrorStream() = ByteArrayInputStream(body.toByteArray(StandardCharsets.UTF_8))
        override fun getCipherSuite(): String = "TLS_AES_128_GCM_SHA256"
        override fun getLocalCertificates(): Array<Certificate>? = null
        override fun getServerCertificates(): Array<Certificate> = emptyArray()
        override fun getPeerPrincipal(): Principal = Principal { "CN=bridge" }
        override fun getLocalPrincipal(): Principal? = null
    }

    private fun client(
        status: Int,
        body: String = "{}",
        provider: FakeTokenProvider = FakeTokenProvider(),
        headers: Map<String, String> = emptyMap(),
    ) = BridgeChangeFeedClient(
        endpoint = "https://192.168.1.20:9443",
        certificateSha256 = "sha256:" + "ab".repeat(32),
        accessTokenProvider = provider,
        connectionFactory = { url -> FakeConnection(url, status, body, headers) },
    )

    @Test
    fun changePageMapsUpsertsAndTombstonesWithoutDecodingOpaqueCursor() {
        val page = client(
            200,
            """{"items":[
                {"sequence":7,"domain":"projects","type":"upsert","id":"project-7","version":2,"created_at":"2026-12-12T00:00:00Z","updated_at":"2026-12-12T00:00:01Z","name":"Alpha"},
                {"sequence":9,"domain":"projects","type":"delete","id":"project-old","version":3,"deleted_at":"2026-12-12T00:00:02Z"}
            ],"limit":100,"next_cursor":"opaque-cursor-v1","window_watermark":12,"retained_floor_sequence":1,"complete":false}""",
        ).changes("projects", "opaque-start")

        assertEquals("opaque-cursor-v1", page.nextCursor)
        assertEquals(12L, page.windowWatermark)
        assertFalse(page.complete)
        assertEquals(2, page.items.size)
        assertEquals(7L, page.items[0].sequence)
        assertEquals("Alpha", org.json.JSONObject(page.items[0].entity!!.payloadJson).getString("name"))
        assertEquals("project-old", page.items[1].tombstone!!.aggregateId)
        assertEquals(9L, page.items[1].tombstone!!.syncSequence)
    }

    @Test
    fun snapshotMapsLegacyZeroWatermarkAndBothOpaqueDomainCursors() {
        val snapshot = client(
            200,
            """{
              "projects":[{"id":"project-1","version":1,"created_at":"2026-12-12T00:00:00Z","updated_at":"2026-12-12T00:00:00Z","name":"Alpha"}],
              "tasks":[{"id":"task-1","version":1,"created_at":"2026-12-12T00:00:00Z","updated_at":"2026-12-12T00:00:00Z","title":"Task"}],
              "tombstones":[{"domain":"projects","id":"project-deleted","version":2,"deleted_at":"2026-12-12T00:00:00Z"}],
              "watermark_sequence":0,"retained_floor_sequence":1,
              "cursors":{"projects":"project-cursor","tasks":"task-cursor"}
            }""",
        ).snapshot()

        assertEquals(0L, snapshot.cursor)
        assertEquals(0L, snapshot.entities.first().syncSequence)
        assertEquals(0L, snapshot.tombstones.single().syncSequence)
        assertEquals("project-cursor", snapshot.opaqueCursors["projects"])
        assertEquals("task-cursor", snapshot.opaqueCursors["tasks"])
    }

    @Test
    fun expiredCursorWithResyncHeaderRequestsSnapshotInsteadOfTreatingItAsTransient() {
        try {
            client(410, headers = mapOf("X-GLAFIRA-Resync" to "required"))
                .changes("tasks", "expired")
            throw AssertionError("Expected full-resync signal")
        } catch (_: ChangeFeedResyncRequired) {
            // Expected protocol response.
        }
    }

    @Test
    fun malformedPersistedCursorRequestsAnAuthoritativeSnapshot() {
        try {
            client(400).changes("projects", "malformed")
            throw AssertionError("Expected full-resync signal")
        } catch (_: ChangeFeedResyncRequired) {
            // The change endpoint treats a malformed opaque cursor as a resync condition.
        }
    }

    @Test
    fun unauthorizedReadInvalidatesTheCachedDeviceSession() {
        val provider = FakeTokenProvider()
        try {
            client(403, provider = provider).snapshot()
            throw AssertionError("Expected a forbidden response")
        } catch (error: ChangeFeedTransportException) {
            assertEquals(403, error.httpStatus)
        }
        assertEquals(1, provider.invalidations)
    }

    @Test
    fun nonRetryableHttpErrorsAreNotMisclassifiedAsNetworkRetries() {
        try {
            client(413).snapshot()
            throw AssertionError("Expected bounded snapshot rejection")
        } catch (error: ChangeFeedTransportException) {
            assertEquals(413, error.httpStatus)
            assertFalse(error.retryable)
        }
    }
}
