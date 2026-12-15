package com.glafira.mobile.chat.crypto

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.google.crypto.tink.integration.android.AndroidKeystore
import java.io.File
import java.security.MessageDigest
import java.security.GeneralSecurityException
import java.util.UUID
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AndroidHpkeKeysetStoreTest {
    @Test
    fun privateKeysetIsStoredProtectedAndSurvivesReload() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val keyId = "instrumentation-${UUID.randomUUID()}"
        val store = AndroidHpkeKeysetStore(context)

        val created = store.create(keyId, 1)
        val loaded = store.load(keyId, 1)

        assertArrayEquals(created.publicKeyset, loaded.publicKeyset)
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(keyId.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
        val file = File(
            context.noBackupFilesDir,
            "glafira/chat-crypto/hpke-$digest-v1.tink",
        )
        assertTrue(file.isFile)
        assertTrue(file.length() > 32)
        assertTrue(file.canonicalPath.startsWith(context.noBackupFilesDir.canonicalPath + File.separator))
    }

    @Test
    fun interruptedProvisioningAliasIsCleanedAndCreationCanRetry() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val keyId = "interrupted-${UUID.randomUUID()}"
        val digest = MessageDigest.getInstance("SHA-256")
            .digest(keyId.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
        val root = File(context.noBackupFilesDir, "glafira/chat-crypto")
        assertTrue(root.exists() || root.mkdirs())
        val marker = File(root, "hpke-$digest-v1.provisioning")
        assertTrue(marker.createNewFile())
        val alias = "glafira.chat.hpke.v1.${digest.take(24)}"
        AndroidKeystore.generateNewAes256GcmKey(alias)

        val created = AndroidHpkeKeysetStore(context).create(keyId, 1)

        assertTrue(created.publicKeyset.isNotEmpty())
        assertFalse(marker.exists())
        assertArrayEquals(created.publicKeyset, AndroidHpkeKeysetStore(context).load(keyId, 1).publicKeyset)
    }

    @Test
    fun rotationKeepsHistoricalPrivateKeysetAndAddsNewVersion() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val keyId = "rotation-${UUID.randomUUID()}"
        val store = AndroidHpkeKeysetStore(context)

        val versionOne = store.create(keyId, 1)
        val versionTwo = store.create(keyId, 2)

        assertArrayEquals(versionOne.publicKeyset, store.load(keyId, 1).publicKeyset)
        assertArrayEquals(versionTwo.publicKeyset, store.load(keyId, 2).publicKeyset)
        assertFalse(versionOne.publicKeyset.contentEquals(versionTwo.publicKeyset))
    }

    @Test
    fun missingKeystoreMasterKeyFailsClosed() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val keyId = "missing-key-${UUID.randomUUID()}"
        val store = AndroidHpkeKeysetStore(context)
        store.create(keyId, 1)

        val digest = MessageDigest.getInstance("SHA-256")
            .digest(keyId.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }
        val alias = "glafira.chat.hpke.v1.${digest.take(24)}"
        AndroidKeystore.deleteKey(alias)

        org.junit.Assert.assertThrows(GeneralSecurityException::class.java) {
            store.load(keyId, 1)
        }
    }
}
