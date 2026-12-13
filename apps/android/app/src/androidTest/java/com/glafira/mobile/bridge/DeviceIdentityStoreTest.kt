package com.glafira.mobile.bridge

import android.content.Context
import android.os.Build
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.IOException
import java.security.InvalidKeyException
import java.security.NoSuchAlgorithmException
import java.security.Signature
import java.util.Base64

@RunWith(AndroidJUnit4::class)
class DeviceIdentityStoreTest {
    private lateinit var context: Context
    private lateinit var store: DeviceIdentityStore

    @Before fun setUp() {
        context = InstrumentationRegistry.getInstrumentation().targetContext
        store = DeviceIdentityStore(context)
        store.deleteForReEnrollment()
    }

    @After fun tearDown() {
        store.deleteForReEnrollment()
    }

    @Test fun createsStableInstallationIdentityAndRawEd25519PublicKey() {
        assumeTrue("Android Keystore Ed25519 requires API 33+", Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
        val first = store.getOrCreateIdentity()
        val recreatedStore = DeviceIdentityStore(context)
        val second = recreatedStore.getOrCreateIdentity()
        assertEquals(first.installationId, second.installationId)
        assertEquals(first.publicKeyBase64, second.publicKeyBase64)
        assertEquals(32, Base64.getDecoder().decode(first.publicKeyBase64).size)
    }

    @Test fun keystorePrivateKeySignsChallengeAndIsNotExportable() {
        assumeTrue("Android Keystore Ed25519 requires API 33+", Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
        val identity = store.getOrCreateIdentity()
        val signatureBytes = store.sign("glafira-device-proof-test".toByteArray(Charsets.UTF_8))
        assertEquals(64, signatureBytes.size)

        val rawPublicKey = Base64.getDecoder().decode(identity.publicKeyBase64)
        val x509 = byteArrayOf(
            0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x03, 0x21, 0x00,
        ) + rawPublicKey
        val keyStore = java.security.KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val publicKey = keyStore.getCertificate("glafira.device.identity.ed25519.v1")?.publicKey
            ?: throw AssertionError("Keystore identity certificate is missing")
        assertTrueCompat(publicKey.encoded.contentEquals(x509))
        val verifier = Signature.getInstance("Ed25519")
        verifier.initVerify(publicKey)
        verifier.update("glafira-device-proof-test".toByteArray(Charsets.UTF_8))
        assertTrueCompat(verifier.verify(signatureBytes))

        val privateKey = keyStore.getKey("glafira.device.identity.ed25519.v1", null)
        assertNotNull(privateKey)
        assertNull("Private key material must not be exportable", (privateKey as java.security.PrivateKey).encoded)
    }

    @Test fun explicitDeletionCreatesANewIdentityOnlyOnNextExplicitRequest() {
        assumeTrue("Android Keystore Ed25519 requires API 33+", Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
        val first = store.getOrCreateIdentity()
        store.deleteForReEnrollment()
        val second = store.getOrCreateIdentity()
        assertNotEquals(first.installationId, second.installationId)
        assertNotEquals(first.publicKeyBase64, second.publicKeyBase64)
    }

    @Test fun missingKeyWithPersistedInstallationIdRequiresReEnrollment() {
        assumeTrue("Android Keystore Ed25519 requires API 33+", Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
        val first = store.getOrCreateIdentity()
        val prefs = context.getSharedPreferences("glafira_device_identity", Context.MODE_PRIVATE)
        val keyStore = java.security.KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        keyStore.deleteEntry("glafira.device.identity.ed25519.v1")
        assertEquals(first.installationId, prefs.getString("installation_id", null))
        assertThrows(DeviceIdentityException.ReEnrollmentRequired::class.java) {
            store.getOrCreateIdentity()
        }
    }

    @Test fun transientKeystoreSigningFailureRemainsRetryable() {
        val classified = classifyDeviceSigningFailure(IOException("temporary Keystore transport failure"))
        assertTrue(classified is DeviceIdentityException.StorageFailure)
    }

    @Test fun invalidSigningKeyRequiresOwnerReEnrollment() {
        val classified = classifyDeviceSigningFailure(InvalidKeyException("key permanently invalidated"))
        assertTrue(classified is DeviceIdentityException.ReEnrollmentRequired)
    }

    @Test fun missingEd25519SignatureAlgorithmIsUnsupported() {
        val classified = classifyDeviceSigningFailure(NoSuchAlgorithmException("Ed25519"))
        assertTrue(classified is DeviceIdentityException.Unsupported)
    }

    @Test fun unsupportedKeystoreProviderFailsClosed() {
        val unsupported = DeviceIdentityStore(context, "GLAFIRA_PROVIDER_NOT_PRESENT")
        assertThrows(DeviceIdentityException.Unsupported::class.java) {
            unsupported.getOrCreateIdentity()
        }
    }

    private fun assertTrueCompat(value: Boolean) {
        org.junit.Assert.assertTrue(value)
    }
}
