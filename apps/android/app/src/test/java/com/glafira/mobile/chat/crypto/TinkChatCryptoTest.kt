package com.glafira.mobile.chat.crypto

import com.google.crypto.tink.aead.AesGcmKey
import com.google.crypto.tink.aead.AesGcmParameters
import java.security.GeneralSecurityException
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class TinkChatCryptoTest {
    @Test
    fun deviceHpkeWrapsAndUnwrapsConversationContentKey() {
        val device = TinkChatCrypto.generateDeviceKeypair()
        val contentKey = TinkChatCrypto.newConversationContentKey()
        val context = TinkChatCrypto.Context.keyEnvelopeV2(
            conversationId = "conversation-01",
            recipientDeviceId = "device-01",
            recipientKeyId = "hpke-key-01",
            recipientKeyVersion = 1,
            contentKeyId = "content-key-01",
        )

        val wrapped = TinkChatCrypto.wrapContentKey(
            contentKey,
            device.publicKeyset,
            context,
        )
        val unwrapped = TinkChatCrypto.unwrapContentKey(
            device.privateKeyset,
            wrapped.encapsulatedKey,
            wrapped.ciphertext,
            context,
        )

        val messageAad = TinkChatCrypto.Context.messageV1(
            conversationId = "conversation-01",
            messageId = "message-01",
            senderDeviceId = "device-01",
            contentKeyId = "content-key-01",
        )
        val plaintext = "GLAFIRA encrypted message".toByteArray()
        val encrypted = contentKey.encrypt(plaintext, messageAad)

        assertEquals(12, encrypted.nonce.size)
        assertEquals(plaintext.size + 16, encrypted.ciphertext.size)
        assertArrayEquals(
            plaintext,
            unwrapped.decrypt(encrypted.nonce, encrypted.ciphertext, messageAad),
        )
    }

    @Test
    fun hpkeEnvelopeRejectsDifferentConversationOrRecipientContext() {
        val device = TinkChatCrypto.generateDeviceKeypair()
        val contentKey = TinkChatCrypto.newConversationContentKey()
        val wrapped = TinkChatCrypto.wrapContentKey(
            contentKey,
            device.publicKeyset,
            TinkChatCrypto.Context.keyEnvelopeV2(
                "conversation-a", "device-a", "key-a", 1, "content-a"
            ),
        )

        assertThrows(GeneralSecurityException::class.java) {
            TinkChatCrypto.unwrapContentKey(
                device.privateKeyset,
                wrapped.encapsulatedKey,
                wrapped.ciphertext,
                TinkChatCrypto.Context.keyEnvelopeV2(
                    "conversation-b", "device-a", "key-a", 1, "content-a"
                ),
            )
        }
        assertThrows(GeneralSecurityException::class.java) {
            TinkChatCrypto.unwrapContentKey(
                device.privateKeyset,
                wrapped.encapsulatedKey,
                wrapped.ciphertext,
                TinkChatCrypto.Context.keyEnvelopeV2(
                    "conversation-a", "device-b", "key-a", 1, "content-a"
                ),
            )
        }
    }

    @Test
    fun hpkeEnvelopeRejectsTamperingAndAnotherDeviceKey() {
        val recipient = TinkChatCrypto.generateDeviceKeypair()
        val otherDevice = TinkChatCrypto.generateDeviceKeypair()
        val contentKey = TinkChatCrypto.newConversationContentKey()
        val context = TinkChatCrypto.Context.keyEnvelopeV2(
            "conversation-01", "device-01", "key-01", 1, "content-01"
        )
        val wrapped = TinkChatCrypto.wrapContentKey(contentKey, recipient.publicKeyset, context)
        val tampered = wrapped.ciphertext.copyOf().also {
            it[it.lastIndex] = (it.last().toInt() xor 1).toByte()
        }

        assertThrows(GeneralSecurityException::class.java) {
            TinkChatCrypto.unwrapContentKey(
                recipient.privateKeyset, wrapped.encapsulatedKey, tampered, context
            )
        }
        assertThrows(GeneralSecurityException::class.java) {
            TinkChatCrypto.unwrapContentKey(
                otherDevice.privateKeyset,
                wrapped.encapsulatedKey,
                wrapped.ciphertext,
                context,
            )
        }
    }

    @Test
    fun messageAeadBindsConversationMessageSenderAndContentKey() {
        val contentKey = TinkChatCrypto.newConversationContentKey()
        val aad = TinkChatCrypto.Context.messageV1(
            "conversation-01", "message-01", "device-01", "content-01"
        )
        val encrypted = contentKey.encrypt("secret".toByteArray(), aad)
        val wrongAad = TinkChatCrypto.Context.messageV1(
            "conversation-01", "message-02", "device-01", "content-01"
        )

        assertThrows(GeneralSecurityException::class.java) {
            contentKey.decrypt(encrypted.nonce, encrypted.ciphertext, wrongAad)
        }
        assertThrows(GeneralSecurityException::class.java) {
            contentKey.decrypt(byteArrayOf(1), encrypted.ciphertext, aad)
        }
    }

    @Test
    fun conversationContentKeyUsesAes256Gcm() {
        val contentKey = TinkChatCrypto.newConversationContentKey()
        val primary = contentKey.keyset.primary.key as AesGcmKey
        assertEquals(32, primary.parameters.keySizeBytes)
        assertEquals(AesGcmParameters.Variant.NO_PREFIX, primary.parameters.variant)
    }

    @Test
    fun publicKeysetIsSerializedWithoutSecretAndRejectsMalformedBytes() {
        val device = TinkChatCrypto.generateDeviceKeypair()
        val parsed = TinkChatCrypto.parseAndValidatePublicKeyset(device.publicKeyset)

        assertNotEquals(0, parsed.keysetInfo.keyInfoCount)
        assertThrows(GeneralSecurityException::class.java) {
            TinkChatCrypto.parseAndValidatePublicKeyset(byteArrayOf(1, 2, 3))
        }
    }
}
