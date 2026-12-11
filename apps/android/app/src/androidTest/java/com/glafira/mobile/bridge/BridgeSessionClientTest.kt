package com.glafira.mobile.bridge

import android.content.Context
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.net.URL
import java.security.Principal
import java.security.cert.Certificate
import java.time.Instant
import java.util.ArrayDeque
import javax.net.ssl.HttpsURLConnection

@RunWith(AndroidJUnit4::class)
class BridgeSessionClientTest {
    private lateinit var context: Context
    private lateinit var enrollmentStore: DeviceEnrollmentStore
    private lateinit var tokenStore: BridgeSessionTokenStore
    private val deviceId = "device-id-01234567890123456789"
    private val accessToken = "T".repeat(43)
    private val signingMessage = "GLAFIRA-DEVICE-SESSION-ISSUE\nchallenge\n$deviceId"

    @Before fun setUp() {
        context = InstrumentationRegistry.getInstrumentation().targetContext
        enrollmentStore = DeviceEnrollmentStore(context).also { it.clear() }
        tokenStore = BridgeSessionTokenStore(context).also { it.clear() }
        java.security.KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            .deleteEntry(BridgeSessionTokenStore.KEY_ALIAS)
        enrollmentStore.save(
            PairingQrPayload(
                bridgeUrl = "https://192.168.1.20:9443",
                certificateSha256 = "sha256:" + "ab".repeat(32),
                pairingCode = "A".repeat(48),
                challenge = "B".repeat(48),
                expiresAt = Instant.now().plusSeconds(120),
            ),
            deviceId,
        )
    }

    @After fun tearDown() {
        tokenStore.clear()
        enrollmentStore.clear()
        java.security.KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
            .deleteEntry(BridgeSessionTokenStore.KEY_ALIAS)
    }

    @Test fun obtainsProofBoundSessionAndCachesOnlyEncryptedToken() {
        val identity = FakeIdentity()
        val calls = mutableListOf<FakeConnection>()
        val queue = ArrayDeque<FakeConnectionSpec>().apply {
            add(FakeConnectionSpec(201, """{"challenge_id":"${"C".repeat(32)}","device_id":"$deviceId","purpose":"issue","signing_message":"$signingMessage","expires_in":60}"""))
            add(FakeConnectionSpec(201, """{"access_token":"$accessToken","token_type":"Bearer","expires_in":43200,"device_id":"$deviceId","scopes":["device:session:self","device:operations:write"]}"""))
        }
        val client = BridgeSessionClient(
            identity = identity,
            enrollmentStore = enrollmentStore,
            tokenStore = tokenStore,
            connectionFactory = { url ->
                FakeConnection(url, queue.removeFirst()).also { calls += it }
            },
        )

        assertEquals(accessToken, client.accessToken())
        assertEquals(signingMessage, identity.signedMessage)
        assertEquals(2, calls.size)
        assertTrue(calls[0].url.path.endsWith("/bridge/v1/devices/$deviceId/session/challenge"))
        assertEquals(0, calls[0].requestBody.size())
        assertEquals("/bridge/v1/session", calls[1].url.path)
        val issueBody = org.json.JSONObject(String(calls[1].requestBody.toByteArray(), Charsets.UTF_8))
        assertEquals("C".repeat(32), issueBody.getString("challenge_id"))
        assertEquals(64, java.util.Base64.getDecoder().decode(issueBody.getString("signature")).size)
        assertNull(calls[1].getRequestProperty("Authorization"))
        assertEquals(accessToken, tokenStore.load(deviceId)?.accessToken)
        assertFalse(context.getSharedPreferences("glafira_bridge_session", Context.MODE_PRIVATE)
            .all.values.any { it == accessToken })

        assertEquals(accessToken, client.accessToken())
        assertEquals(2, calls.size)
    }

    @Test fun unapprovedDeviceCannotObtainOrPersistSession() {
        val calls = mutableListOf<FakeConnection>()
        val client = BridgeSessionClient(
            identity = FakeIdentity(),
            enrollmentStore = enrollmentStore,
            tokenStore = tokenStore,
            connectionFactory = { url ->
                FakeConnection(url, FakeConnectionSpec(401, "{}")).also { calls += it }
            },
        )
        try {
            client.accessToken()
            throw AssertionError("Expected unapproved-device rejection")
        } catch (error: BridgeSessionClientException.HttpFailure) {
            assertEquals(401, error.statusCode)
        }
        assertEquals(1, calls.size)
        assertNull(tokenStore.load(deviceId))
    }

    @Test fun mismatchedDeviceIdInSessionResponseIsRejected() {
        val queue = ArrayDeque<FakeConnectionSpec>().apply {
            add(FakeConnectionSpec(201, """{"challenge_id":"${"C".repeat(32)}","device_id":"$deviceId","purpose":"issue","signing_message":"$signingMessage","expires_in":60}"""))
            add(FakeConnectionSpec(201, """{"access_token":"$accessToken","token_type":"Bearer","expires_in":43200,"device_id":"other-device-id-012345678901","scopes":["device:session:self"]}"""))
        }
        val client = BridgeSessionClient(
            identity = FakeIdentity(),
            enrollmentStore = enrollmentStore,
            tokenStore = tokenStore,
            connectionFactory = { url -> FakeConnection(url, queue.removeFirst()) },
        )
        try {
            client.accessToken()
            throw AssertionError("Expected device binding rejection")
        } catch (_: BridgeSessionClientException.InvalidResponse) {
            assertNull(tokenStore.load(deviceId))
        }
    }

    @Test fun logoutRevokesServerSessionAndClearsLocalCiphertext() {
        val queue = ArrayDeque<FakeConnectionSpec>().apply {
            add(FakeConnectionSpec(201, """{"challenge_id":"${"C".repeat(32)}","device_id":"$deviceId","purpose":"issue","signing_message":"$signingMessage","expires_in":60}"""))
            add(FakeConnectionSpec(201, """{"access_token":"$accessToken","token_type":"Bearer","expires_in":43200,"device_id":"$deviceId","scopes":["device:session:self"]}"""))
            add(FakeConnectionSpec(204, ""))
        }
        val calls = mutableListOf<FakeConnection>()
        val client = BridgeSessionClient(
            identity = FakeIdentity(),
            enrollmentStore = enrollmentStore,
            tokenStore = tokenStore,
            connectionFactory = { url -> FakeConnection(url, queue.removeFirst()).also { calls += it } },
        )
        assertEquals(accessToken, client.accessToken())
        assertTrue(client.logout())
        assertEquals("/bridge/v1/session/logout", calls.last().url.path)
        assertEquals("Bearer $accessToken", calls.last().getRequestProperty("Authorization"))
        assertNull(tokenStore.load(deviceId))
    }

    private class FakeIdentity : DeviceIdentityProvider {
        var signedMessage: String? = null
        override fun getOrCreateIdentity() = DeviceIdentity("installation-id", "A".repeat(44))
        override fun sign(challenge: ByteArray): ByteArray {
            signedMessage = String(challenge, Charsets.UTF_8)
            return ByteArray(64) { 7 }
        }
    }

    private data class FakeConnectionSpec(val status: Int, val response: String)

    private class FakeConnection(url: URL, private val spec: FakeConnectionSpec) : HttpsURLConnection(url) {
        val requestBody = ByteArrayOutputStream()
        override fun connect() = Unit
        override fun disconnect() = Unit
        override fun usingProxy(): Boolean = false
        override fun getResponseCode(): Int = spec.status
        override fun getInputStream(): InputStream = ByteArrayInputStream(spec.response.toByteArray(Charsets.UTF_8))
        override fun getOutputStream(): OutputStream = requestBody
        override fun getCipherSuite(): String = "TLS_AES_128_GCM_SHA256"
        override fun getLocalCertificates(): Array<Certificate>? = null
        override fun getServerCertificates(): Array<Certificate> = emptyArray()
        override fun getPeerPrincipal(): Principal = Principal { "CN=bridge" }
        override fun getLocalPrincipal(): Principal? = null
    }
}
