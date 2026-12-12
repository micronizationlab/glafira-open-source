package com.glafira.mobile.sync

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.glafira.mobile.bridge.BridgeConnectionProvider
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.DeviceIdentityProvider
import com.glafira.mobile.bridge.DeviceSession
import com.glafira.mobile.bridge.OwnerContextStore
import com.glafira.mobile.bridge.PairingQrPayload
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.time.Instant
import java.util.concurrent.atomic.AtomicInteger

@RunWith(AndroidJUnit4::class)
class OutboxSyncRuntimeTest {
    private val context by lazy { InstrumentationRegistry.getInstrumentation().targetContext }
    private lateinit var ownerStore: OwnerContextStore
    private lateinit var bridgeStore: BridgeConnectionStore
    private val ownerId = "owner-runtime-pairing-123456"
    private val deviceId = "device-runtime-pairing-123456"

    @Before
    fun setUp() {
        ownerStore = OwnerContextStore(context).also { it.clear() }
        bridgeStore = BridgeConnectionStore(context).also { it.clear() }
        ownerStore.saveAfterOwnerAuthentication(ownerId)
        savePairing()
    }

    @After
    fun tearDown() {
        ownerStore.clear()
        bridgeStore.clear()
    }

    @Test
    fun pairingChangeDuringSessionIssuePreventsRuntimeFromCachingOrReturningSession() {
        val originalPairing = bridgeStore.load() ?: throw AssertionError("pairing setup failed")
        val issueCalls = AtomicInteger()
        val fakeSessionClient = object : BridgeReadTransport {
            override fun issueSession(): DeviceSession {
                if (issueCalls.incrementAndGet() == 1) {
                    bridgeStore.clear()
                }
                return DeviceSession(
                    accessToken = "T".repeat(43),
                    expiresAt = Instant.now().plusSeconds(900),
                    scopes = setOf("device:session:self", "device:operations:write", "device:projects:read"),
                    bridgeConnection = originalPairing,
                )
            }

            override fun getJson(path: String, session: DeviceSession): String =
                throw AssertionError("read transport is not used by the token provider test")
        }
        val runtime = AndroidOutboxSyncRuntime(
            context = context,
            ownerId = ownerId,
            expectedDeviceId = deviceId,
            sessionClientFactory = { _: DeviceIdentityProvider, _: BridgeConnectionProvider ->
                fakeSessionClient
            },
        )

        try {
            try {
                runtime.validateReady()
                throw AssertionError("stale pairing must reject the first issued session")
            } catch (expected: IllegalStateException) {
                assertTrue(expected.message.orEmpty().contains("pairing changed"))
            }

            savePairing()
            runtime.validateReady()
            assertEquals("a rejected session must not be cached", 2, issueCalls.get())
        } finally {
            runtime.close()
        }
    }

    @Test
    fun sharedReadSessionDoesNotRequireOperationWriteGrant() {
        val pairing = bridgeStore.load() ?: throw AssertionError("pairing setup failed")
        val fakeSessionClient = object : BridgeReadTransport {
            override fun issueSession(): DeviceSession = DeviceSession(
                accessToken = "R".repeat(43),
                expiresAt = Instant.now().plusSeconds(900),
                scopes = setOf("device:session:self", "device:projects:read"),
                bridgeConnection = pairing,
            )

            override fun getJson(path: String, session: DeviceSession): String =
                throw AssertionError("read transport is not used by this validation test")
        }
        val runtime = AndroidOutboxSyncRuntime(
            context = context,
            ownerId = ownerId,
            expectedDeviceId = deviceId,
            sessionClientFactory = { _: DeviceIdentityProvider, _: BridgeConnectionProvider ->
                fakeSessionClient
            },
        )
        try {
            runtime.validateReady()
        } finally {
            runtime.close()
        }
    }

    @Test
    fun operationWriteSessionDoesNotRequireSharedReadGrant() {
        val pairing = bridgeStore.load() ?: throw AssertionError("pairing setup failed")
        val fakeSessionClient = object : BridgeReadTransport {
            override fun issueSession(): DeviceSession = DeviceSession(
                accessToken = "W".repeat(43),
                expiresAt = Instant.now().plusSeconds(900),
                scopes = setOf("device:session:self", "device:operations:write"),
                bridgeConnection = pairing,
            )

            override fun getJson(path: String, session: DeviceSession): String =
                throw AssertionError("read transport is not used by this validation test")
        }
        val runtime = AndroidOutboxSyncRuntime(
            context = context,
            ownerId = ownerId,
            expectedDeviceId = deviceId,
            sessionClientFactory = { _: DeviceIdentityProvider, _: BridgeConnectionProvider ->
                fakeSessionClient
            },
        )
        try {
            runtime.validateReady()
        } finally {
            runtime.close()
        }
    }

    @Test
    fun pairingReplacementAfterSessionIssueCannotRetargetAnExistingTransport() {
        val originalPairing = bridgeStore.load() ?: throw AssertionError("pairing setup failed")
        val issueCalls = AtomicInteger()
        val fakeSessionClient = object : BridgeReadTransport {
            override fun issueSession(): DeviceSession {
                issueCalls.incrementAndGet()
                return DeviceSession(
                    accessToken = "T".repeat(43),
                    expiresAt = Instant.now().plusSeconds(900),
                    scopes = setOf("device:session:self", "device:operations:write"),
                    bridgeConnection = originalPairing,
                )
            }

            override fun getJson(path: String, session: DeviceSession): String =
                throw AssertionError("read transport is not used by the token provider test")
        }
        val runtime = AndroidOutboxSyncRuntime(
            context = context,
            ownerId = ownerId,
            expectedDeviceId = deviceId,
            sessionClientFactory = { _: DeviceIdentityProvider, _: BridgeConnectionProvider ->
                fakeSessionClient
            },
        )

        try {
            runtime.validateReady()
            assertEquals(1, issueCalls.get())
            bridgeStore.save(
                PairingQrPayload(
                    bridgeUrl = "https://192.168.1.21:9443",
                    certificateSha256 = "sha256:" + "cd".repeat(32),
                    pairingCode = "C".repeat(48),
                    challenge = "D".repeat(48),
                    expiresAt = Instant.now().plusSeconds(120),
                ),
                deviceId,
            )
            try {
                runtime.validateReady()
                throw AssertionError("a replacement pairing must not retarget the existing transport")
            } catch (expected: IllegalStateException) {
                assertTrue(expected.message.orEmpty().contains("pairing changed"))
            }
            assertEquals("the stale runtime must not issue a replacement session", 1, issueCalls.get())
        } finally {
            runtime.close()
        }
    }

    private fun savePairing() {
        bridgeStore.save(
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
}
