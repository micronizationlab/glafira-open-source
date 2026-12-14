package com.glafira.mobile.chat.crypto

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.google.crypto.tink.InsecureSecretKeyAccess
import com.google.crypto.tink.TinkProtoKeysetFormat
import com.google.crypto.tink.config.TinkConfig2026
import com.google.crypto.tink.integration.android.AndroidKeystore
import java.io.File
import java.io.FileOutputStream
import java.security.GeneralSecurityException
import java.util.UUID
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AndroidChatKeysetStoreTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val deviceId = "instrumentation-\u0024{UUID.randomUUID()}"
    private lateinit var store: AndroidChatKeysetStore

    @Before
    fun setUp() {
        store = AndroidChatKeysetStore(context, deviceId)
    }

    @After
    fun tearDown() {
        val files = listOf(
            store.deviceKeysetFileForTest(1),
            store.keysetFileForTest("conversation-test", "content-key-test"),
        )
        files.forEach { file ->
            file.delete()
            File(file.path + ".bak").delete()
            File(file.path + ".new").delete()
        }
        if (AndroidKeystore.hasKey(store.masterAliasForTest())) {
            AndroidKeystore.deleteKey(store.masterAliasForTest())
        }
    }

    @Test
    fun encryptedKeysetsSurviveStoreRecreationAndRemainOutsideBackup() {
        val privateKeyset = store.loadOrCreateDeviceHpkePrivateKeyset(1)
        val publicKeyset = ChatCryptoPrimitives.serializePublicHpkeKeyset(privateKeyset)
        assertTrue(publicKeyset.isNotEmpty())

        val content = store.createConversationContentKeyset(
            "conversation-test", "content-key-test",
        )
        val file = store.keysetFileForTest("conversation-test", "content-key-test")
        assertTrue(file.isFile)
        assertTrue(file.absolutePath.startsWith(context.noBackupFilesDir.absolutePath))

        val encryptedBytes = file.readBytes()
        assertThrows(GeneralSecurityException::class.java) {
            TinkProtoKeysetFormat.parseKeyset(
                encryptedBytes,
                InsecureSecretKeyAccess.get(),
                TinkConfig2026.get(),
            )
        }

        val reloaded = AndroidChatKeysetStore(context, deviceId)
            .loadConversationContentKeyset("conversation-test", "content-key-test")
        val metadata = ChatMessageAssociatedData(
            "conversation-test", "message-1", deviceId, 1,
        )
        val plaintext = "persisted encrypted keyset".toByteArray()
        val ciphertext = ChatCryptoPrimitives.encryptMessage(content, plaintext, metadata.encode())
        assertArrayEquals(
            plaintext,
            ChatCryptoPrimitives.decryptMessage(reloaded, ciphertext, metadata.encode()),
        )
    }

    @Test
    fun missingKeystoreMasterKeyFailsClosedWithoutReplacingExistingKeysets() {
        store.createConversationContentKeyset("conversation-test", "content-key-test")
        val file = store.keysetFileForTest("conversation-test", "content-key-test")
        val original = file.readBytes()
        val alias = store.masterAliasForTest()

        AndroidKeystore.deleteKey(alias)
        assertFalse(AndroidKeystore.hasKey(alias))

        assertThrows(MissingKeystoreMasterKeyException::class.java) {
            AndroidChatKeysetStore(context, deviceId)
                .loadConversationContentKeyset("conversation-test", "content-key-test")
        }
        assertThrows(MissingKeystoreMasterKeyException::class.java) {
            AndroidChatKeysetStore(context, deviceId)
                .createConversationContentKeyset("conversation-other", "content-key-other")
        }

        assertTrue("Original encrypted keyset must be preserved", file.isFile)
        assertArrayEquals(original, file.readBytes())
        assertFalse("Missing master key must not be silently regenerated", AndroidKeystore.hasKey(alias))
    }

    @Test
    fun corruptedEncryptedKeysetFailsClosedAndIsPreserved() {
        store.createConversationContentKeyset("conversation-test", "content-key-test")
        val file = store.keysetFileForTest("conversation-test", "content-key-test")
        val originalLength = file.length()
        val damaged = file.readBytes()
        damaged[damaged.lastIndex] = (damaged.last().toInt() xor 0x01).toByte()
        FileOutputStream(file, false).use { output ->
            output.write(damaged)
            output.fd.sync()
        }

        assertThrows(GeneralSecurityException::class.java) {
            AndroidChatKeysetStore(context, deviceId)
                .loadConversationContentKeyset("conversation-test", "content-key-test")
        }
        assertTrue(file.isFile)
        assertTrue(file.length() == originalLength)
    }
}
