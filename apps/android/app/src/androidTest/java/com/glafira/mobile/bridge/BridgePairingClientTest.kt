package com.glafira.mobile.bridge

import android.content.Context
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotSame
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.net.URL
import java.nio.charset.StandardCharsets
import java.security.Principal
import java.security.cert.Certificate
import java.time.Instant
import java.util.Base64
import javax.net.ssl.HttpsURLConnection

class BridgePairingClientTest {
    private val now = Instant.parse("2026-12-10T12:00:00Z")

    private fun payload(
        expiresAt: Instant = now.plusSeconds(120),
    ) = PairingQrPayload(
        bridgeUrl = "https://192.168.1.20:9443",
        certificateSha256 = "sha256:" + "ab".repeat(32),
        pairingCode = "A".repeat(48),
        challenge = "challenge-\u03c0-\u0433\u043b\u0430\u0444\u0438\u0440\u0430",
        expiresAt = expiresAt,
    )

    @Test
    fun sendsOnlyExpectedFieldsAndSignsExactUtf8Challenge() {
        val identity = RecordingIdentity()
        val response = """{"device_id":"DDDDDDDDDDDDDDDDDDDDDDDD","status":"pending","key_fingerprint":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}"""
        val connection = FakeHttpsConnection(URL("https://192.168.1.20:9443/bridge/v1/pairing/claim"), response)
        val defaultHostnameVerifier = connection.hostnameVerifier
        val client = BridgePairingClient(identity, { connection }, { now })

        val result = client.claim(payload(), "  Realme 8i  ")

        assertEquals("D".repeat(24), result.deviceId)
        assertEquals(payload().challenge.toByteArray(StandardCharsets.UTF_8).toList(), identity.signedBytes!!.toList())
        assertEquals("POST", connection.requestMethod)
        assertEquals("/bridge/v1/pairing/claim", connection.url.path)
        assertEquals("application/json; charset=utf-8", connection.getRequestProperty("Content-Type"))
        assertEquals("no-store", connection.getRequestProperty("Cache-Control"))
        assertEquals(defaultHostnameVerifier, connection.hostnameVerifier)
        assertNotSame(HttpsURLConnection.getDefaultSSLSocketFactory(), connection.sslSocketFactory)

        val body = JSONObject(connection.requestBytes())
        assertEquals(
            setOf("pairing_code", "device_name", "public_key", "signature"),
            body.keys().asSequence().toSet(),
        )
        assertEquals("A".repeat(48), body.getString("pairing_code"))
        assertEquals("Realme 8i", body.getString("device_name"))
        assertEquals(identity.identity.publicKeyBase64, body.getString("public_key"))
        assertEquals(Base64.getEncoder().encodeToString(ByteArray(64) { 7 }), body.getString("signature"))
        assertTrue(connection.disconnected)
    }

    @Test
    fun persistsServerIssuedDeviceIdOnlyAfterPendingClaimSucceeds() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val enrollment = DeviceEnrollmentStore(context)
        enrollment.clear()
        val connection = FakeHttpsConnection(
            URL("https://192.168.1.20:9443/bridge/v1/pairing/claim"),
            """{"device_id":"DDDDDDDDDDDDDDDDDDDDDDDD","status":"pending"}""",
        )
        val client = BridgePairingClient(
            RecordingIdentity(),
            { connection },
            { now },
            enrollment,
        )
        val result = client.claim(payload(), "Android")
        assertEquals(result.deviceId, enrollment.load()?.deviceId)
        assertEquals(payload().bridgeUrl, enrollment.load()?.bridgeUrl)
        enrollment.clear()
    }

    @Test
    fun refusesExpiredChallengeBeforeOpeningNetworkConnection() {
        var opened = false
        val client = BridgePairingClient(
            RecordingIdentity(),
            { opened = true; FakeHttpsConnection(it, "{}") },
            { now },
        )
        assertThrows(IllegalArgumentException::class.java) {
            client.claim(payload(now.minusSeconds(1)), "Android")
        }
        assertFalse(opened)
    }

    @Test
    fun refusesResponseThatDoesNotConfirmPendingOwnerApproval() {
        val connection = FakeHttpsConnection(
            URL("https://192.168.1.20:9443/bridge/v1/pairing/claim"),
            """{"device_id":"DDDDDDDDDDDDDDDDDDDDDDDD","status":"trusted"}""",
        )
        val client = BridgePairingClient(RecordingIdentity(), { connection }, { now })
        assertThrows(PairingClientException::class.java) {
            client.claim(payload(), "Android")
        }
    }

    @Test
    fun rejectsNonAcceptedHttpStatusWithoutTreatingItAsSuccess() {
        val connection = FakeHttpsConnection(
            URL("https://192.168.1.20:9443/bridge/v1/pairing/claim"),
            "{}",
            409,
        )
        val client = BridgePairingClient(RecordingIdentity(), { connection }, { now })
        val error = assertThrows(PairingClientException::class.java) {
            client.claim(payload(), "Android")
        }
        assertTrue(error.message!!.contains("invalid, expired or already used"))
    }

    @Test
    fun rejectsInvalidDeviceNameBeforeNetworkAccess() {
        var opened = false
        val client = BridgePairingClient(
            RecordingIdentity(),
            { opened = true; FakeHttpsConnection(it, "{}") },
            { now },
        )
        assertThrows(IllegalArgumentException::class.java) {
            client.claim(payload(), "bad\nname")
        }
        assertFalse(opened)
    }

    private class RecordingIdentity : DeviceIdentityProvider {
        val identity = DeviceIdentity(
            installationId = "test-installation",
            publicKeyBase64 = Base64.getEncoder().encodeToString(ByteArray(32) { 3 }),
        )
        var signedBytes: ByteArray? = null

        override fun getOrCreateIdentity(): DeviceIdentity = identity

        override fun sign(challenge: ByteArray): ByteArray {
            signedBytes = challenge.copyOf()
            return ByteArray(64) { 7 }
        }
    }

    private class FakeHttpsConnection(
        url: URL,
        private val responseBody: String,
        private val status: Int = HTTP_ACCEPTED,
    ) : HttpsURLConnection(url) {
        private val request = ByteArrayOutputStream()
        var disconnected = false
            private set

        override fun connect() = Unit
        override fun disconnect() { disconnected = true }
        override fun usingProxy(): Boolean = false
        override fun getOutputStream(): OutputStream = request
        override fun getInputStream(): InputStream =
            ByteArrayInputStream(responseBody.toByteArray(StandardCharsets.UTF_8))
        override fun getResponseCode(): Int = status
        override fun getCipherSuite(): String = "TLS_FAKE"
        override fun getLocalCertificates(): Array<Certificate>? = null
        override fun getServerCertificates(): Array<Certificate>? = null
        override fun getPeerPrincipal(): Principal? = null
        override fun getLocalPrincipal(): Principal? = null

        fun requestBytes(): String = request.toString(StandardCharsets.UTF_8.name())
    }
}
