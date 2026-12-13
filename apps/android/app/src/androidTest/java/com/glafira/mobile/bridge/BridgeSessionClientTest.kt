package com.glafira.mobile.bridge

import com.glafira.mobile.sync.OutboxSyncScheduler
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import androidx.test.platform.app.InstrumentationRegistry
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.URL
import java.security.Principal
import java.security.cert.Certificate
import java.time.Instant
import java.util.ArrayDeque
import java.util.Base64
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import javax.net.ssl.HttpsURLConnection

private class FakeBridgeIdentity : DeviceIdentityProvider {
    var signedMessage: String? = null

    override fun getOrCreateIdentity() = DeviceIdentity(
        installationId = "device-installation-123456",
        publicKeyBase64 = "AA==",
    )

    override fun sign(challenge: ByteArray): ByteArray {
        signedMessage = String(challenge, Charsets.UTF_8)
        return ByteArray(64) { index -> index.toByte() }
    }
}

private class FakeBridgeConnection(
    url: URL,
    private val status: Int,
    private val responseBody: String,
    private val onResponse: (() -> Unit)? = null,
) : HttpsURLConnection(url) {
    val requestBody = ByteArrayOutputStream()

    override fun connect() = Unit
    override fun disconnect() = Unit
    override fun usingProxy() = false
    override fun getResponseCode(): Int {
        onResponse?.invoke()
        return status
    }
    override fun getInputStream() = ByteArrayInputStream(responseBody.toByteArray(Charsets.UTF_8))
    override fun getOutputStream() = requestBody
    override fun getCipherSuite(): String = "TLS_TEST"
    override fun getLocalCertificates(): Array<Certificate>? = null
    override fun getServerCertificates(): Array<Certificate> = emptyArray()
    override fun getPeerPrincipal(): Principal? = null
    override fun getLocalPrincipal(): Principal? = null
}

class BridgeSessionClientTest {
    private val bridgeConnection = BridgeConnection(
        bridgeUrl = "https://bridge.example.test:8443",
        certificateSha256 = "sha256:" + "ab".repeat(32),
        deviceId = "device-installation-123456",
    )

    @Test
    fun sha256PinParserAcceptsOnlyThirtyTwoByteFingerprints() {
        val parsed = BridgeTlsPinning.parseSha256Fingerprint(bridgeConnection.certificateSha256)
        assertEquals(32, parsed.size)
        assertTrue(parsed.all { it == 0xab.toByte() })
    }

    @Test(expected = IllegalArgumentException::class)
    fun sha256PinParserRejectsWrongLength() {
        BridgeTlsPinning.parseSha256Fingerprint("sha256:abcd")
    }

    @Test(expected = IllegalArgumentException::class)
    fun sha256PinParserRejectsNonHexadecimalInput() {
        BridgeTlsPinning.parseSha256Fingerprint("sha256:" + "gg".repeat(32))
    }

    @Test
    fun sessionJsonParserRequiresBearerTokenAndMatchingDeviceMetadata() {
        val parser = AndroidBridgeSessionJsonParser()
        val token = "T".repeat(43)
        val valid = """{"access_token":"$token","token_type":"Bearer","expires_in":900,"device_id":"${bridgeConnection.deviceId}","owner_scope_id":"owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","scopes":["device:session:self","device:projects:read"]}"""
        val parsed = parser.parseSession(valid)
        assertEquals(bridgeConnection.deviceId, parsed.deviceId)
        assertEquals("Bearer", parsed.tokenType)
        assertEquals("owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef", parsed.ownerScopeId)
        assertTrue(parsed.scopes.contains("device:session:self"))

        // Older additive-v1 peers may omit owner_scope_id; shared reads remain compatible,
        // while the write scheduler independently requires a non-null authenticated scope.
        val legacy = valid.replace(
            ",\"owner_scope_id\":\"owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef\"",
            "",
        )
        assertEquals(null, parser.parseSession(legacy).ownerScopeId)

        val wrongDevice = valid.replace(bridgeConnection.deviceId, "bad")
        try {
            parser.parseSession(wrongDevice)
            throw AssertionError("Expected device identifier validation")
        } catch (_: IllegalArgumentException) {
        }

        val wrongType = valid.replace("\"Bearer\"", "\"Basic\"")
        try {
            parser.parseSession(wrongType)
            throw AssertionError("Expected bearer token type validation")
        } catch (_: IllegalArgumentException) {
        }

        val unknownScope = valid.replace("\"device:projects:read\"", "\"owner:admin\"")
        try {
            parser.parseSession(unknownScope)
            throw AssertionError("Expected scope allowlist validation")
        } catch (_: IllegalArgumentException) {
        }
    }

    @Test
    fun authenticatedProofBoundSessionPersistsStableOwnerScopeWithoutPersistingBearerToken() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val ownerStore = OwnerContextStore(context).also { it.clear() }
        val bridgeStore = BridgeConnectionStore(context).also { it.clear() }
        bridgeStore.save(
            PairingQrPayload(
                bridgeUrl = bridgeConnection.bridgeUrl,
                certificateSha256 = bridgeConnection.certificateSha256,
                pairingCode = "A".repeat(48),
                challenge = "B".repeat(48),
                expiresAt = Instant.now().plusSeconds(120),
            ),
            bridgeConnection.deviceId,
        )
        val ownerScopeId = "owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
        val replies = ArrayDeque(
            listOf(
                """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"GLAFIRA-DEVICE-SESSION|challenge","expires_in":60}""",
                """{"access_token":"${"T".repeat(43)}","token_type":"Bearer","expires_in":900,"device_id":"${bridgeConnection.deviceId}","owner_scope_id":"$ownerScopeId","scopes":["device:session:self","device:projects:read"]}""",
            )
        )
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = bridgeStore,
            connectionFactory = { url -> FakeBridgeConnection(url, 201, replies.removeFirst()) },
            onAuthenticatedSession = { ownerScopeId, expectedConnection ->
                ownerStore.saveAfterAuthenticatedSession(ownerScopeId, expectedConnection)
            },
        )

        try {
            assertEquals(null, ownerStore.currentOwnerScopeId())
            val session = client.issueSession()
            assertEquals(ownerScopeId, session.ownerScopeId)
            assertEquals(ownerScopeId, ownerStore.currentOwnerScopeId())
            assertFalse(context.getSharedPreferences("glafira_owner_context", 0).all.values
                .any { it == session.accessToken })
            try {
                ownerStore.saveAfterAuthenticatedSession("owner_0123456789abcdefghijklmnopqrstuv")
                throw AssertionError("owner scope must not silently rebind")
            } catch (_: IllegalStateException) {
            }
        } finally {
            ownerStore.clear()
            bridgeStore.clear()
        }
    }

    @Test
    fun pairingReplacementBeforeAuthenticatedScopePersistenceRejectsOldSessionScope() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val ownerStore = OwnerContextStore(context).also { it.clear() }
        val bridgeStore = BridgeConnectionStore(context).also { it.clear() }
        val replacementScope = "owner_0123456789abcdefghijklmnopqrstuv"
        val replacementDevice = "device-replacement-123456"
        val replacementPayload = PairingQrPayload(
            bridgeUrl = "https://replacement-bridge.example.test:9443",
            certificateSha256 = "sha256:" + "cd".repeat(32),
            pairingCode = "E".repeat(48),
            challenge = "F".repeat(48),
            expiresAt = Instant.now().plusSeconds(120),
        )
        bridgeStore.save(
            PairingQrPayload(
                bridgeUrl = bridgeConnection.bridgeUrl,
                certificateSha256 = bridgeConnection.certificateSha256,
                pairingCode = "A".repeat(48),
                challenge = "B".repeat(48),
                expiresAt = Instant.now().plusSeconds(120),
            ),
            bridgeConnection.deviceId,
        )
        val ownerScopeId = "owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
        val replies = ArrayDeque(
            listOf(
                """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"GLAFIRA-DEVICE-SESSION|challenge","expires_in":60}""",
                """{"access_token":"${"T".repeat(43)}","token_type":"Bearer","expires_in":900,"device_id":"${bridgeConnection.deviceId}","owner_scope_id":"$ownerScopeId","scopes":["device:session:self","device:projects:read"]}""",
            )
        )
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = bridgeStore,
            connectionFactory = { url -> FakeBridgeConnection(url, 201, replies.removeFirst()) },
            onAuthenticatedSession = { staleScope, expectedConnection ->
                OutboxSyncScheduler.withPairingMutation {
                    ownerStore.clear()
                    bridgeStore.save(replacementPayload, replacementDevice)
                    ownerStore.saveAfterAuthenticatedSession(replacementScope)
                }
                ownerStore.saveAfterAuthenticatedSession(staleScope, expectedConnection)
            },
        )

        try {
            try {
                client.issueSession()
                throw AssertionError("A session from the replaced pairing must not persist its owner scope")
            } catch (_: IllegalStateException) {
            }
            assertEquals(replacementScope, ownerStore.currentOwnerScopeId())
            assertEquals(replacementDevice, bridgeStore.load()?.deviceId)
        } finally {
            ownerStore.clear()
            bridgeStore.clear()
        }
    }

    @Test
    fun challengeJsonParserRejectsExpiredOrOversizedChallenge() {
        val parser = AndroidBridgeSessionJsonParser()
        val valid = parser.parseChallenge(
            """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"signed message","expires_in":60}"""
        )
        assertEquals("C".repeat(32), valid.challengeId)
        try {
            parser.parseChallenge(
                """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"signed message","expires_in":0}"""
            )
            throw AssertionError("Expected expired challenge rejection")
        } catch (_: IllegalArgumentException) {
        }
    }

    @Test
    fun sessionChallengeIsSignedAndBearerTokenRemainsInMemory() {
        val identity = FakeBridgeIdentity()
        val connectionProvider = object : BridgeConnectionProvider {
            override fun load() = bridgeConnection
        }
        val replies = ArrayDeque(
            listOf(
                """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"GLAFIRA-DEVICE-SESSION|${"C".repeat(32)}","expires_in":60}""",
                """{"access_token":"${"T".repeat(43)}","token_type":"Bearer","expires_in":900,"device_id":"${bridgeConnection.deviceId}","owner_scope_id":"owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","scopes":["device:session:self","device:projects:read"]}""",
            )
        )
        val connections = mutableListOf<FakeBridgeConnection>()
        val client = BridgeSessionClient(
            identity = identity,
            connectionStore = connectionProvider,
            connectionFactory = { url ->
                val connection = FakeBridgeConnection(url, 201, replies.removeFirst())
                connections.add(connection)
                connection
            },
            now = { Instant.parse("2026-12-11T11:00:00Z") },
        )

        val session = client.issueSession()

        assertEquals("GLAFIRA-DEVICE-SESSION|${"C".repeat(32)}", identity.signedMessage)
        assertEquals("T".repeat(43), session.accessToken)
        assertTrue(session.scopes.contains("device:projects:read"))
        assertEquals(Instant.parse("2026-12-11T11:15:00Z"), session.expiresAt)
        assertEquals(2, connections.size)
        assertTrue(connections[0].url.path.endsWith("/bridge/v1/devices/${bridgeConnection.deviceId}/session/challenge"))
        assertTrue(connections[1].url.path.endsWith("/bridge/v1/session"))
        val proof = String(connections[1].requestBody.toByteArray(), Charsets.UTF_8)
        assertTrue(proof.contains("\"challenge_id\":\"${"C".repeat(32)}\""))
        assertTrue(proof.contains(Base64.getEncoder().encodeToString(ByteArray(64) { it.toByte() })))
        assertFalse(proof.contains(session.accessToken))
        assertFalse(connections.any { it.getRequestProperty("Authorization") != null })
    }

    @Test(expected = IllegalArgumentException::class)
    fun sessionClientRejectsSessionBoundToDifferentDevice() {
        val connectionProvider = object : BridgeConnectionProvider {
            override fun load() = bridgeConnection
        }
        val replies = ArrayDeque(
            listOf(
                """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"GLAFIRA-DEVICE-SESSION|${"C".repeat(32)}","expires_in":60}""",
                """{"access_token":"${"T".repeat(43)}","token_type":"Bearer","expires_in":900,"device_id":"other-device-identifier-123456","owner_scope_id":"owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","scopes":["device:session:self","device:projects:read"]}""",
            )
        )
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = connectionProvider,
            connectionFactory = { url -> FakeBridgeConnection(url, 201, replies.removeFirst()) },
        )
        client.issueSession()
    }

    @Test
    fun pairingRemovalDuringChallengeRequestDiscardsIssuedSession() {
        assertPairingChangeDuringSessionIssue(changeAtRequest = 1, replacement = null)
    }

    @Test
    fun pairingReplacementDuringSessionResponseDiscardsIssuedSession() {
        assertPairingChangeDuringSessionIssue(
            changeAtRequest = 2,
            replacement = bridgeConnection.copy(
                bridgeUrl = "https://replacement-bridge.example.test:9443",
                certificateSha256 = "sha256:" + "cd".repeat(32),
            ),
        )
    }

    private fun assertPairingChangeDuringSessionIssue(
        changeAtRequest: Int,
        replacement: BridgeConnection?,
    ) {
        val currentBridge = AtomicReference<BridgeConnection?>(bridgeConnection)
        val responseEntered = CountDownLatch(1)
        val releaseResponse = CountDownLatch(1)
        val requestCount = AtomicInteger()
        val failure = AtomicReference<Throwable?>()
        val provider = object : BridgeConnectionProvider {
            override fun load() = currentBridge.get()
        }
        val replies = ArrayDeque(
            listOf(
                """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"GLAFIRA-DEVICE-SESSION|challenge","expires_in":60}""",
                """{"access_token":"${"T".repeat(43)}","token_type":"Bearer","expires_in":900,"device_id":"${bridgeConnection.deviceId}","owner_scope_id":"owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","scopes":["device:session:self","device:operations:write"]}""",
            )
        )
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = provider,
            connectionFactory = { url ->
                val request = requestCount.incrementAndGet()
                FakeBridgeConnection(url, 201, replies.removeFirst()) {
                    if (request == changeAtRequest) {
                        responseEntered.countDown()
                        check(releaseResponse.await(5, TimeUnit.SECONDS)) {
                            "test did not release the in-flight Bridge response"
                        }
                    }
                }
            },
        )
        val worker = Thread {
            try {
                client.issueSession()
                failure.set(AssertionError("Expected pairing-change rejection"))
            } catch (error: Throwable) {
                failure.set(error)
            }
        }

        worker.start()
        assertTrue("Bridge request did not reach the blocked response", responseEntered.await(5, TimeUnit.SECONDS))
        currentBridge.set(replacement)
        releaseResponse.countDown()
        worker.join(5_000)

        assertFalse("session issuance thread did not finish", worker.isAlive)
        val error = failure.get()
        assertTrue("expected BridgeHttpException but got $error", error is BridgeHttpException)
        assertEquals(409, (error as BridgeHttpException).statusCode)
        assertEquals(changeAtRequest, requestCount.get())
    }

    @Test
    fun bearerTokenCannotBeSentToBridgeAfterPairingChanges() {
        var currentBridge = bridgeConnection
        val provider = object : BridgeConnectionProvider {
            override fun load() = currentBridge
        }
        val replies = ArrayDeque(
            listOf(
                201 to """{"challenge_id":"${"C".repeat(32)}","device_id":"${bridgeConnection.deviceId}","purpose":"issue","signing_message":"GLAFIRA-DEVICE-SESSION|challenge","expires_in":60}""",
                201 to """{"access_token":"${"T".repeat(43)}","token_type":"Bearer","expires_in":900,"device_id":"${bridgeConnection.deviceId}","owner_scope_id":"owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef","scopes":["device:session:self","device:projects:read"]}""",
            )
        )
        val connections = mutableListOf<FakeBridgeConnection>()
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = provider,
            connectionFactory = { url ->
                val reply = replies.removeFirst()
                FakeBridgeConnection(url, reply.first, reply.second).also { connections += it }
            },
            now = { Instant.parse("2026-12-11T11:00:00Z") },
        )

        val session = client.issueSession()
        currentBridge = bridgeConnection.copy(
            bridgeUrl = "https://other-bridge.example.test:9443",
            certificateSha256 = "sha256:" + "cd".repeat(32),
        )

        try {
            client.getJson("/bridge/v1/projects?limit=10", session)
            throw AssertionError("Expected pairing-change rejection")
        } catch (error: BridgeHttpException) {
            assertEquals(409, error.statusCode)
        }
        assertEquals(2, connections.size)
        assertTrue(connections.none { it.url.host == "other-bridge.example.test" })
    }

    @Test
    fun readTransportAllowsOnlyScopedOpaqueChangeAndSnapshotPaths() {
        val session = DeviceSession(
            "test-access-token-0123456789-0123456789",
            Instant.parse("2026-12-11T12:00:00Z"),
            setOf("device:projects:read"),
            bridgeConnection,
        )
        val connections = mutableListOf<FakeBridgeConnection>()
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = object : BridgeConnectionProvider {
                override fun load() = bridgeConnection
            },
            connectionFactory = { url ->
                FakeBridgeConnection(url, 200, """{"items":[],"next_cursor":"opaque_cursor_123","complete":true}""")
                    .also { connections += it }
            },
        )

        assertTrue(client.getJson("/bridge/v1/changes/projects?limit=32", session).contains("next_cursor"))
        assertTrue(
            client.getJson(
                "/bridge/v1/snapshots/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa?limit=250&cursor=opaque_cursor_123",
                session,
            ).contains("next_cursor")
        )
        client.postJson("/bridge/v1/snapshots?limit=250", session)

        assertEquals(3, connections.size)
        assertEquals(listOf("GET", "GET", "POST"), connections.map { it.requestMethod })
        assertTrue(connections.all { it.getRequestProperty("Cache-Control") == "no-store" })
    }

    @Test(expected = IllegalArgumentException::class)
    fun snapshotCreationRejectsUnboundedOrNonAllowlistedPathsBeforeConnecting() {
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = object : BridgeConnectionProvider {
                override fun load() = bridgeConnection
            },
            connectionFactory = { throw AssertionError("Connection must not be opened") },
        )
        client.postJson("/bridge/v1/snapshots?limit=32000", DeviceSession(
            "test-access-token-0123456789-0123456789",
            Instant.parse("2026-12-11T12:00:00Z"),
            setOf("device:projects:read"),
            bridgeConnection,
        ))
    }

    @Test(expected = IllegalArgumentException::class)
    fun readTransportRejectsNonAllowlistedPathsBeforeConnecting() {
        val client = BridgeSessionClient(
            identity = FakeBridgeIdentity(),
            connectionStore = object : BridgeConnectionProvider {
                override fun load() = bridgeConnection
            },
            connectionFactory = { throw AssertionError("Connection must not be opened") },
        )
        client.getJson("/bridge/v1/admin/secrets", DeviceSession(
            "test-access-token-0123456789-0123456789",
            Instant.parse("2026-12-11T12:00:00Z"),
            setOf("device:projects:read"),
        ))
    }
}
