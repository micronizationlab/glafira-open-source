package com.glafira.mobile.chat.crypto

import com.google.crypto.tink.PrivateKey
import java.security.GeneralSecurityException
import java.util.Arrays
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Test

class ChatCryptoPrimitivesTest {
    @Test
    fun hpkeWrapAndUnwrapUsesContractSuiteAndThirtyTwoByteEncapsulation() {
        val recipientPrivate = ChatCryptoPrimitives.newDeviceHpkePrivateKeyset()
        val publicBytes = ChatCryptoPrimitives.serializePublicHpkeKeyset(recipientPrivate)
        val recipientPublic = ChatCryptoPrimitives.parseAndValidatePublicHpkeKeyset(publicBytes)
        assertFalse(recipientPublic.getPrimary().key is PrivateKey)

        val contentKeyset = ChatCryptoPrimitives.newConversationContentKeyset()
        val context = encodeHpkeContext(
            "conversation-a", "content-key-1", "device-b", "hpke-key-3", 3,
        )
        val wrapped = ChatCryptoPrimitives.wrapContentKeyset(
            contentKeyset, recipientPublic, context,
        )
        assertEquals(32, wrapped.encapsulatedKey.size)
        assertFalse(wrapped.ciphertext.isEmpty())

        val restored = ChatCryptoPrimitives.unwrapContentKeyset(
            recipientPrivate, wrapped.encapsulatedKey, wrapped.ciphertext, context,
        )
        val metadata = ChatMessageAssociatedData(
            conversationId = "conversation-a",
            messageId = "message-1",
            senderDeviceId = "device-a",
            schemaVersion = 1,
        )
        val plaintext = "end-to-end encrypted chat body".toByteArray()
        val ciphertext = ChatCryptoPrimitives.encryptMessage(
            contentKeyset, plaintext, metadata.encode(),
        )
        assertFalse(ciphertext.contentEquals(plaintext))
        assertArrayEquals(
            plaintext,
            ChatCryptoPrimitives.decryptMessage(restored, ciphertext, metadata.encode()),
        )
    }

    @Test
    fun hpkeContextBindsConversationContentKeyRecipientAndKeyVersion() {
        val recipientPrivate = ChatCryptoPrimitives.newDeviceHpkePrivateKeyset()
        val recipientPublic = ChatCryptoPrimitives.parseAndValidatePublicHpkeKeyset(
            ChatCryptoPrimitives.serializePublicHpkeKeyset(recipientPrivate),
        )
        val content = ChatCryptoPrimitives.newConversationContentKeyset()
        val context = encodeHpkeContext("conversation-a", "key-a", "device-b", "hpke-1", 1)
        val wrapped = ChatCryptoPrimitives.wrapContentKeyset(content, recipientPublic, context)
        val changedContext = encodeHpkeContext("conversation-b", "key-a", "device-b", "hpke-1", 1)

        assertThrows(GeneralSecurityException::class.java) {
            ChatCryptoPrimitives.unwrapContentKeyset(
                recipientPrivate, wrapped.encapsulatedKey, wrapped.ciphertext, changedContext,
            )
        }
    }

    @Test
    fun hpkeTamperAndMessageAssociatedDataMismatchFailClosed() {
        val recipientPrivate = ChatCryptoPrimitives.newDeviceHpkePrivateKeyset()
        val recipientPublic = ChatCryptoPrimitives.parseAndValidatePublicHpkeKeyset(
            ChatCryptoPrimitives.serializePublicHpkeKeyset(recipientPrivate),
        )
        val content = ChatCryptoPrimitives.newConversationContentKeyset()
        val context = encodeHpkeContext("conversation-a", "key-a", "device-b", "hpke-1", 1)
        val wrapped = ChatCryptoPrimitives.wrapContentKeyset(content, recipientPublic, context)
        val damaged = wrapped.ciphertext.copyOf()
        damaged[damaged.lastIndex] = (damaged.last().toInt() xor 0x01).toByte()

        assertThrows(GeneralSecurityException::class.java) {
            ChatCryptoPrimitives.unwrapContentKeyset(
                recipientPrivate, wrapped.encapsulatedKey, damaged, context,
            )
        }

        val metadata = ChatMessageAssociatedData("conversation-a", "message-1", "device-a", 1)
        val otherMetadata = ChatMessageAssociatedData("conversation-a", "message-2", "device-a", 1)
        val message = "authenticated message".toByteArray()
        val encrypted = ChatCryptoPrimitives.encryptMessage(content, message, metadata.encode())
        assertThrows(GeneralSecurityException::class.java) {
            ChatCryptoPrimitives.decryptMessage(content, encrypted, otherMetadata.encode())
        }
        Arrays.fill(damaged, 0)
    }
}
