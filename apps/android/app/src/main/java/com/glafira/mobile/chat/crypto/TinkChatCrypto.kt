package com.glafira.mobile.chat.crypto

import com.google.crypto.tink.Aead
import com.google.crypto.tink.HybridDecrypt
import com.google.crypto.tink.HybridEncrypt
import com.google.crypto.tink.InsecureSecretKeyAccess
import com.google.crypto.tink.KeysetHandle
import com.google.crypto.tink.config.RegistryConfiguration
import com.google.crypto.tink.TinkProtoKeysetFormat
import com.google.crypto.tink.aead.AesGcmKey
import com.google.crypto.tink.aead.AesGcmParameters
import com.google.crypto.tink.hybrid.HpkeParameters
import com.google.crypto.tink.hybrid.HybridConfig
import com.google.crypto.tink.hybrid.HpkePublicKey
import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.nio.charset.StandardCharsets
import java.security.GeneralSecurityException

/**
 * Tink-only implementation of the accepted GLAFIRA chat cryptographic boundary.
 *
 * This class does not implement cryptographic algorithms or key serialization. It uses
 * Tink HPKE (X25519/HKDF-SHA256/AES-128-GCM, NO_PREFIX) for device key wrapping and
 * Tink AEAD for message content. The server receives only public Tink keysets and
 * opaque encrypted envelopes.
 */
object TinkChatCrypto {
    private const val HPKE_ENCAPSULATED_KEY_BYTES = 32
    private const val AES_GCM_NONCE_BYTES = 12
    private const val AES_GCM_TAG_BYTES = 16

    private val hpkeParameters: HpkeParameters by lazy {
        HpkeParameters.builder()
            .setKemId(HpkeParameters.KemId.DHKEM_X25519_HKDF_SHA256)
            .setKdfId(HpkeParameters.KdfId.HKDF_SHA256)
            .setAeadId(HpkeParameters.AeadId.AES_128_GCM)
            .setVariant(HpkeParameters.Variant.NO_PREFIX)
            .build()
    }

    @Volatile
    private var registered = false

    @Synchronized
    private fun ensureRegistered() {
        if (!registered) {
            HybridConfig.register()
            registered = true
        }
    }

    data class DeviceKeypair internal constructor(
        internal val privateKeyset: KeysetHandle,
        val publicKeyset: ByteArray,
    )

    data class EncryptedContent(
        val nonce: ByteArray,
        val ciphertext: ByteArray,
    )

    data class WrappedContentKey(
        val encapsulatedKey: ByteArray,
        val ciphertext: ByteArray,
    )

    class ConversationContentKey internal constructor(
        internal val keyset: KeysetHandle,
        private val primitive: Aead,
    ) {
        fun encrypt(plaintext: ByteArray, associatedData: ByteArray): EncryptedContent {
            val combined = primitive.encrypt(plaintext, associatedData)
            try {
                if (combined.size <= AES_GCM_NONCE_BYTES + AES_GCM_TAG_BYTES) {
                    throw GeneralSecurityException("AES-GCM output is truncated")
                }
                return EncryptedContent(
                    nonce = combined.copyOfRange(0, AES_GCM_NONCE_BYTES),
                    ciphertext = combined.copyOfRange(AES_GCM_NONCE_BYTES, combined.size),
                )
            } finally {
                combined.fill(0)
            }
        }

        fun decrypt(
            nonce: ByteArray,
            ciphertext: ByteArray,
            associatedData: ByteArray,
        ): ByteArray {
            if (
                nonce.size != AES_GCM_NONCE_BYTES ||
                ciphertext.size < AES_GCM_TAG_BYTES
            ) {
                throw GeneralSecurityException("AES-GCM envelope is malformed")
            }
            val combined = nonce + ciphertext
            return try {
                primitive.decrypt(combined, associatedData)
            } finally {
                combined.fill(0)
            }
        }
    }

    @Throws(GeneralSecurityException::class)
    fun generateDeviceKeypair(): DeviceKeypair {
        ensureRegistered()
        val privateKeyset = KeysetHandle.generateNew(hpkeParameters)
        return DeviceKeypair(
            privateKeyset = privateKeyset,
            publicKeyset = serializePublicKeyset(privateKeyset),
        )
    }

    @Throws(GeneralSecurityException::class)
    fun serializePublicKeyset(privateKeyset: KeysetHandle): ByteArray {
        ensureRegistered()
        val publicKeyset = privateKeyset.publicKeysetHandle
        validateRecipientKeyset(publicKeyset)
        return TinkProtoKeysetFormat.serializeKeysetWithoutSecret(
            publicKeyset,
            RegistryConfiguration.get(),
        )
    }

    @Throws(GeneralSecurityException::class)
    fun parseAndValidatePublicKeyset(serialized: ByteArray): KeysetHandle {
        ensureRegistered()
        val handle = TinkProtoKeysetFormat.parseKeysetWithoutSecret(
            serialized,
            RegistryConfiguration.get(),
        )
        validateRecipientKeyset(handle)
        return handle
    }

    private fun validateRecipientKeyset(handle: KeysetHandle) {
        if (handle.keysetInfo.keyInfoCount != 1) {
            throw GeneralSecurityException("Recipient keyset must contain exactly one key")
        }
        val key = handle.primary.key as? HpkePublicKey
            ?: throw GeneralSecurityException("Recipient keyset is not an HPKE public key")
        val parameters = key.parameters
        if (
            parameters.kemId != HpkeParameters.KemId.DHKEM_X25519_HKDF_SHA256 ||
            parameters.kdfId != HpkeParameters.KdfId.HKDF_SHA256 ||
            parameters.aeadId != HpkeParameters.AeadId.AES_128_GCM ||
            parameters.variant !== HpkeParameters.Variant.NO_PREFIX ||
            key.outputPrefix.size() != 0
        ) {
            throw GeneralSecurityException("Recipient HPKE keyset uses an unsupported parameter set")
        }
    }

    @Throws(GeneralSecurityException::class)
    fun newConversationContentKey(): ConversationContentKey {
        ensureRegistered()
        val parameters = AesGcmParameters.builder()
            .setIvSizeBytes(AES_GCM_NONCE_BYTES)
            .setKeySizeBytes(32)
            .setTagSizeBytes(AES_GCM_TAG_BYTES)
            .setVariant(AesGcmParameters.Variant.NO_PREFIX)
            .build()
        val keyset = KeysetHandle.generateNew(parameters)
        validateContentKeyset(keyset)
        return ConversationContentKey(keyset, keyset.getPrimitive(Aead::class.java))
    }

    @Throws(GeneralSecurityException::class)
    fun wrapContentKey(
        contentKey: ConversationContentKey,
        recipientPublicKeyset: ByteArray,
        contextInfo: ByteArray,
    ): WrappedContentKey {
        validateContentKeyset(contentKey.keyset)
        val recipient = parseAndValidatePublicKeyset(recipientPublicKeyset)
        val hybridEncrypt = recipient.getPrimitive(HybridEncrypt::class.java)
        val serializedContentKey = TinkProtoKeysetFormat.serializeKeyset(
            contentKey.keyset,
            InsecureSecretKeyAccess.get(),
            RegistryConfiguration.get(),
        )
        try {
            val combined = hybridEncrypt.encrypt(serializedContentKey, contextInfo)
            if (combined.size <= HPKE_ENCAPSULATED_KEY_BYTES) {
                throw GeneralSecurityException("Tink HPKE output is truncated")
            }
            return WrappedContentKey(
                encapsulatedKey = combined.copyOfRange(0, HPKE_ENCAPSULATED_KEY_BYTES),
                ciphertext = combined.copyOfRange(HPKE_ENCAPSULATED_KEY_BYTES, combined.size),
            )
        } finally {
            serializedContentKey.fill(0)
        }
    }

    @Throws(GeneralSecurityException::class)
    fun unwrapContentKey(
        recipientPrivateKeyset: KeysetHandle,
        encapsulatedKey: ByteArray,
        ciphertext: ByteArray,
        contextInfo: ByteArray,
    ): ConversationContentKey {
        ensureRegistered()
        serializePublicKeyset(recipientPrivateKeyset)
        if (encapsulatedKey.size != HPKE_ENCAPSULATED_KEY_BYTES || ciphertext.isEmpty()) {
            throw GeneralSecurityException("HPKE envelope is malformed")
        }
        val combined = encapsulatedKey + ciphertext
        val serializedContentKey = try {
            recipientPrivateKeyset.getPrimitive(HybridDecrypt::class.java)
                .decrypt(combined, contextInfo)
        } finally {
            combined.fill(0)
        }
        try {
            val keyset = TinkProtoKeysetFormat.parseKeyset(
                serializedContentKey,
                InsecureSecretKeyAccess.get(),
                RegistryConfiguration.get(),
            )
            validateContentKeyset(keyset)
            return ConversationContentKey(keyset, keyset.getPrimitive(Aead::class.java))
        } finally {
            serializedContentKey.fill(0)
        }
    }

    private fun validateContentKeyset(handle: KeysetHandle) {
        if (handle.keysetInfo.keyInfoCount != 1) {
            throw GeneralSecurityException("Conversation content keyset must contain exactly one key")
        }
        val key = handle.primary.key as? AesGcmKey
            ?: throw GeneralSecurityException("Conversation content keyset is not AES-GCM")
        val parameters = key.parameters
        if (
            parameters.keySizeBytes != 32 ||
            parameters.variant !== AesGcmParameters.Variant.NO_PREFIX
        ) {
            throw GeneralSecurityException("Conversation content keyset must use Tink AES-256-GCM")
        }
    }

    /**
     * Canonical, length-prefixed metadata used only as HPKE contextInfo / AEAD associated data.
     * This is not a cryptographic primitive or a replacement for Tink serialization.
     */
    object Context {
        fun keyEnvelopeV2(
            conversationId: String,
            recipientDeviceId: String,
            recipientKeyId: String,
            recipientKeyVersion: Int,
            contentKeyId: String,
        ): ByteArray = encode(
            "glafira.chat.key-envelope",
            "2.0",
            "TINK_PROTOBUF_KEYSET_V1",
            "HPKE",
            "BASE",
            "DHKEM_X25519_HKDF_SHA256",
            "HKDF_SHA256",
            "AES_128_GCM",
            conversationId,
            recipientDeviceId,
            recipientKeyId,
            positiveVersion(recipientKeyVersion),
            contentKeyId,
        )

        fun messageV1(
            conversationId: String,
            messageId: String,
            senderDeviceId: String,
            contentKeyId: String,
        ): ByteArray = encode(
            "glafira.chat.message",
            "1.0",
            "AES_256_GCM",
            conversationId,
            messageId,
            senderDeviceId,
            contentKeyId,
        )

        fun privateKeysetStorage(keyId: String, keyVersion: Int): ByteArray = encode(
            "glafira.chat.device-keyset.v1",
            keyId,
            positiveVersion(keyVersion),
        )

        private fun positiveVersion(value: Int): String {
            require(value > 0) { "key version must be positive" }
            return value.toString()
        }

        private fun encode(domain: String, vararg fields: String): ByteArray {
            val values = listOf(domain) + fields
            require(values.all { it.isNotBlank() && it.length <= 128 }) {
                "chat cryptographic context fields must be non-empty and bounded"
            }
            val output = ByteArrayOutputStream()
            DataOutputStream(output).use { data ->
                data.write("GLAFIRA-CHAT-CONTEXT".toByteArray(StandardCharsets.UTF_8))
                data.writeByte(0)
                data.writeInt(values.size)
                values.forEach { value ->
                    val bytes = value.toByteArray(StandardCharsets.UTF_8)
                    data.writeInt(bytes.size)
                    data.write(bytes)
                }
            }
            return output.toByteArray()
        }
    }
}
