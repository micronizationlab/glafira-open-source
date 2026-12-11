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
import java.security.KeyStore
import java.time.Instant

@RunWith(AndroidJUnit4::class)
class BridgeSessionTokenStoreTest {
    private lateinit var context: Context
    private lateinit var store: BridgeSessionTokenStore
    private val deviceId = "device-id-01234567890123456789"
    private val token = "session_token_012345678901234567890123456789012345"

    @Before fun setUp() {
        context = InstrumentationRegistry.getInstrumentation().targetContext
        store = BridgeSessionTokenStore(context)
        store.clear()
        deleteKey()
    }

    @After fun tearDown() {
        store.clear()
        deleteKey()
    }

    @Test fun encryptsAndRestoresTokenWithoutPlaintextPreferenceValue() {
        val expiry = Instant.now().plusSeconds(3600)
        store.save(deviceId, token, expiry)
        val prefs = context.getSharedPreferences("glafira_bridge_session", Context.MODE_PRIVATE)
        val ciphertext = prefs.getString("access_token_ciphertext", null)
        val iv = prefs.getString("access_token_iv", null)
        assertTrue(ciphertext != null && ciphertext.isNotBlank())
        assertTrue(iv != null && iv.isNotBlank())
        assertFalse(ciphertext!!.contains(token))
        assertFalse(prefs.all.values.any { it == token })
        val restored = store.load(deviceId)
        assertEquals(token, restored?.accessToken)
        assertEquals(expiry, restored?.expiresAt)
    }

    @Test fun ciphertextIsBoundToDeviceIdByAuthenticatedAssociatedData() {
        store.save(deviceId, token, Instant.now().plusSeconds(3600))
        val prefs = context.getSharedPreferences("glafira_bridge_session", Context.MODE_PRIVATE)
        prefs.edit().putString("server_device_id", "device-id-98765432109876543210").commit()
        try {
            store.load("device-id-98765432109876543210")
            throw AssertionError("Expected authenticated-data failure")
        } catch (_: BridgeSessionTokenStoreException.Corrupt) {
            assertNull(prefs.getString("access_token_ciphertext", null))
        }
    }

    @Test fun expiredSessionIsClearedWithoutReturningToken() {
        store.save(deviceId, token, Instant.now().plusSeconds(60))
        assertNull(store.load(deviceId, Instant.now().plusSeconds(120)))
        val prefs = context.getSharedPreferences("glafira_bridge_session", Context.MODE_PRIVATE)
        assertNull(prefs.getString("access_token_ciphertext", null))
    }

    @Test fun tamperedCiphertextFailsClosedAndClearsStoredMaterial() {
        store.save(deviceId, token, Instant.now().plusSeconds(3600))
        val prefs = context.getSharedPreferences("glafira_bridge_session", Context.MODE_PRIVATE)
        prefs.edit().putString("access_token_ciphertext", "AAAA").commit()
        try {
            store.load(deviceId)
            throw AssertionError("Expected corrupted ciphertext failure")
        } catch (_: BridgeSessionTokenStoreException.Corrupt) {
            assertNull(prefs.getString("access_token_ciphertext", null))
            assertNull(prefs.getString("access_token_iv", null))
        }
    }

    @Test fun lostKeystoreKeyRequiresReauthenticationAndNeverFallsBackToPlaintext() {
        store.save(deviceId, token, Instant.now().plusSeconds(3600))
        deleteKey()
        try {
            store.load(deviceId)
            throw AssertionError("Expected missing Keystore key failure")
        } catch (_: BridgeSessionTokenStoreException.Corrupt) {
            val prefs = context.getSharedPreferences("glafira_bridge_session", Context.MODE_PRIVATE)
            assertNull(prefs.getString("access_token_ciphertext", null))
        }
    }

    @Test fun enrollmentStorePersistsOnlyValidatedServerReferenceAndPinnedEndpoint() {
        val enrollment = DeviceEnrollmentStore(context)
        enrollment.clear()
        val payload = PairingQrPayload(
            bridgeUrl = "https://192.168.1.20:9443",
            certificateSha256 = "sha256:" + "ab".repeat(32),
            pairingCode = "A".repeat(48),
            challenge = "B".repeat(48),
            expiresAt = Instant.now().plusSeconds(120),
        )
        enrollment.save(payload, deviceId)
        assertEquals(deviceId, enrollment.load()?.deviceId)
        assertEquals(payload.bridgeUrl, enrollment.load()?.bridgeUrl)
        enrollment.clear()
        assertNull(enrollment.load())
    }

    private fun deleteKey() {
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        keyStore.deleteEntry(BridgeSessionTokenStore.KEY_ALIAS)
    }
}
