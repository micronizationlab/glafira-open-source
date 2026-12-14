package com.glafira.mobile.chat.crypto

import android.content.Context
import com.google.crypto.tink.KeysetHandle
import java.security.GeneralSecurityException

data class ChatDeviceHpkePublicKey(
    val deviceId: String,
    val keyId: String,
    val keyVersion: Int,
    val publicKeyset: ByteArray,
    val algorithm: String = "HPKE",
    val kem: String = "DHKEM_X25519_HKDF_SHA256",
    val kdf: String = "HKDF_SHA256",
    val aead: String = "AES_128_GCM",
    val keysetFormat: String = "TINK_PROTOBUF_KEYSET_V1",
)

data class ChatWrappedContentKeyV2(
    val schemaVersion: String = "2.0",
    val deviceId: String,
    val keyId: String,
    val deviceKeyId: String,
    val deviceKeyVersion: Int,
    val contentKeyFormat: String = "TINK_PROTOBUF_KEYSET_V1",
    val algorithm: String = "HPKE",
    val mode: String = "BASE",
    val kem: String = "DHKEM_X25519_HKDF_SHA256",
    val kdf: String = "HKDF_SHA256",
    val aead: String = "AES_128_GCM",
    val encapsulatedKey: ByteArray,
    val ciphertext: ByteArray,
)

class ChatCryptoManager(
    context: Context,
    private val deviceId: String,
) {
    private val store = AndroidChatKeysetStore(context, deviceId)

    fun deviceHpkePublicKey(keyId: String, keyVersion: Int): ChatDeviceHpkePublicKey {
        requireIdentifier(keyId, "keyId")
        require(keyVersion >= 1) { "keyVersion must be positive" }
        val privateKeyset = store.loadOrCreateDeviceHpkePrivateKeyset(keyVersion)
        val publicKeyset = ChatCryptoPrimitives.serializePublicHpkeKeyset(privateKeyset)
        return ChatDeviceHpkePublicKey(
            deviceId = deviceId,
            keyId = keyId,
            keyVersion = keyVersion,
            publicKeyset = publicKeyset,
        )
    }

    fun createConversationContentKeyset(conversationId: String, contentKeyId: String) {
        store.createConversationContentKeyset(conversationId, contentKeyId)
    }

    fun wrapConversationContentKey(
        conversationId: String,
        contentKeyId: String,
        recipient: ChatDeviceHpkePublicKey,
    ): ChatWrappedContentKeyV2 {
        validateRecipient(recipient)
        val contentKeyset = store.loadConversationContentKeyset(conversationId, contentKeyId)
        val recipientKeyset =
            ChatCryptoPrimitives.parseAndValidatePublicHpkeKeyset(recipient.publicKeyset)
        val contextInfo = encodeHpkeContext(
            conversationId,
            contentKeyId,
            recipient.deviceId,
            recipient.keyId,
            recipient.keyVersion,
        )
        val wrapped = ChatCryptoPrimitives.wrapContentKeyset(
            contentKeyset,
            recipientKeyset,
            contextInfo,
        )
        return ChatWrappedContentKeyV2(
            deviceId = recipient.deviceId,
            keyId = contentKeyId,
            deviceKeyId = recipient.keyId,
            deviceKeyVersion = recipient.keyVersion,
            encapsulatedKey = wrapped.encapsulatedKey,
            ciphertext = wrapped.ciphertext,
        )
    }

    fun unwrapConversationContentKey(conversationId: String, envelope: ChatWrappedContentKeyV2) {
        requireIdentifier(conversationId, "conversationId")
        if (envelope.schemaVersion != "2.0" ||
            envelope.deviceId != deviceId ||
            envelope.contentKeyFormat != "TINK_PROTOBUF_KEYSET_V1" ||
            envelope.algorithm != "HPKE" ||
            envelope.mode != "BASE" ||
            envelope.kem != "DHKEM_X25519_HKDF_SHA256" ||
            envelope.kdf != "HKDF_SHA256" ||
            envelope.aead != "AES_128_GCM" ||
            envelope.deviceKeyVersion < 1
        ) {
            throw GeneralSecurityException("V2 key envelope metadata is invalid")
        }
        val privateKeyset = store.loadOrCreateDeviceHpkePrivateKeyset(envelope.deviceKeyVersion)
        val contextInfo = encodeHpkeContext(
            conversationId,
            envelope.keyId,
            deviceId,
            envelope.deviceKeyId,
            envelope.deviceKeyVersion,
        )
        val contentKeyset = ChatCryptoPrimitives.unwrapContentKeyset(
            privateKeyset,
            envelope.encapsulatedKey,
            envelope.ciphertext,
            contextInfo,
        )
        store.importConversationContentKeyset(conversationId, envelope.keyId, contentKeyset)
    }

    fun encryptMessage(
        conversationId: String,
        contentKeyId: String,
        metadata: ChatMessageAssociatedData,
        plaintext: ByteArray,
    ): ByteArray {
        if (metadata.conversationId != conversationId) {
            throw GeneralSecurityException("Message AAD conversation does not match the keyset")
        }
        val keyset = store.loadConversationContentKeyset(conversationId, contentKeyId)
        return ChatCryptoPrimitives.encryptMessage(keyset, plaintext, metadata.encode())
    }

    fun decryptMessage(
        conversationId: String,
        contentKeyId: String,
        metadata: ChatMessageAssociatedData,
        ciphertext: ByteArray,
    ): ByteArray {
        if (metadata.conversationId != conversationId) {
            throw GeneralSecurityException("Message AAD conversation does not match the keyset")
        }
        val keyset = store.loadConversationContentKeyset(conversationId, contentKeyId)
        return ChatCryptoPrimitives.decryptMessage(keyset, ciphertext, metadata.encode())
    }

    private fun validateRecipient(recipient: ChatDeviceHpkePublicKey) {
        requireIdentifier(recipient.deviceId, "recipient.deviceId")
        requireIdentifier(recipient.keyId, "recipient.keyId")
        if (recipient.keyVersion < 1 ||
            recipient.algorithm != "HPKE" ||
            recipient.kem != "DHKEM_X25519_HKDF_SHA256" ||
            recipient.kdf != "HKDF_SHA256" ||
            recipient.aead != "AES_128_GCM" ||
            recipient.keysetFormat != "TINK_PROTOBUF_KEYSET_V1"
        ) {
            throw GeneralSecurityException("Recipient HPKE public-key record is incompatible")
        }
    }

    private fun requireIdentifier(value: String, name: String) {
        require(value.isNotBlank() && value.length <= 128) { "$name is invalid" }
    }
}
