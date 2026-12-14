package com.glafira.mobile.chat.crypto

import com.google.crypto.tink.Aead
import com.google.crypto.tink.HybridDecrypt
import com.google.crypto.tink.HybridEncrypt
import com.google.crypto.tink.InsecureSecretKeyAccess
import com.google.crypto.tink.KeysetHandle
import com.google.crypto.tink.PrivateKey
import com.google.crypto.tink.TinkProtoKeysetFormat
import com.google.crypto.tink.config.TinkConfig2026
import com.google.crypto.tink.aead.AesGcmParameters
import com.google.crypto.tink.aead.PredefinedAeadParameters
import com.google.crypto.tink.hybrid.HpkeParameters
import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.nio.charset.StandardCharsets
import java.security.GeneralSecurityException
import java.util.Arrays

internal object ChatCryptoPrimitives {
    private val configuration = TinkConfig2026.get()
    private const val X25519_ENCAPSULATED_KEY_BYTES = 32
    private const val MAX_CONTEXT_BYTES = 4096

    fun newDeviceHpkePrivateKeyset(): KeysetHandle =
        KeysetHandle.generateNew(hpkeParameters(), configuration)

    fun newConversationContentKeyset(): KeysetHandle =
        KeysetHandle.generateNew(PredefinedAeadParameters.AES256_GCM, configuration)

    fun serializePublicHpkeKeyset(privateKeyset: KeysetHandle): ByteArray {
        validateHpkePrivateKeyset(privateKeyset)
        val publicKeyset = privateKeyset.getPublicKeysetHandle()
        return TinkProtoKeysetFormat.serializeKeyset(
            publicKeyset,
            InsecureSecretKeyAccess.get(),
            configuration,
        )
    }

    fun parseAndValidatePublicHpkeKeyset(serialized: ByteArray): KeysetHandle {
        if (serialized.isEmpty() || serialized.size > MAX_CONTEXT_BYTES * 2) {
            throw GeneralSecurityException("HPKE public keyset size is invalid")
        }
        val handle = TinkProtoKeysetFormat.parseKeyset(
            serialized,
            InsecureSecretKeyAccess.get(),
            configuration,
        )
        if (handle.size() != 1 || handle.getPrimary().key is PrivateKey) {
            throw GeneralSecurityException("HPKE public keyset shape or key material is invalid")
        }
        validateHpkeParameters(handle.getPrimary().key.parameters)
        handle.getPrimitive(configuration, HybridEncrypt::class.java)
        return handle
    }

    fun validateHpkePrivateKeyset(handle: KeysetHandle) {
        if (handle.size() != 1 || handle.getPrimary().key !is PrivateKey) {
            throw GeneralSecurityException("HPKE private keyset shape is invalid")
        }
        validateHpkeParameters(handle.getPrimary().key.parameters)
        handle.getPrimitive(configuration, HybridDecrypt::class.java)
    }

    fun validateConversationContentKeyset(handle: KeysetHandle) {
        if (handle.size() != 1) {
            throw GeneralSecurityException("Conversation content keyset must contain exactly one key")
        }
        val parameters = handle.getPrimary().key.parameters as? AesGcmParameters
            ?: throw GeneralSecurityException("Conversation content keyset is not AES-GCM")
        if (parameters.keySizeBytes != 32 ||
            parameters.ivSizeBytes != 12 ||
            parameters.tagSizeBytes != 16 ||
            parameters.variant != AesGcmParameters.Variant.TINK
        ) {
            throw GeneralSecurityException("Conversation content keyset parameters are not AES-256-GCM")
        }
        handle.getPrimitive(configuration, Aead::class.java)
    }

    fun wrapContentKeyset(
        contentKeyset: KeysetHandle,
        recipientPublicKeyset: KeysetHandle,
        contextInfo: ByteArray,
    ): WrappedKeyBytes {
        validateConversationContentKeyset(contentKeyset)
        if (contextInfo.isEmpty() || contextInfo.size > MAX_CONTEXT_BYTES) {
            throw GeneralSecurityException("HPKE context info is invalid")
        }
        val plaintext = TinkProtoKeysetFormat.serializeKeyset(
            contentKeyset,
            InsecureSecretKeyAccess.get(),
            configuration,
        )
        try {
            val encryptor = recipientPublicKeyset.getPrimitive(
                configuration,
                HybridEncrypt::class.java,
            )
            val combined = encryptor.encrypt(plaintext, contextInfo)
            if (combined.size <= X25519_ENCAPSULATED_KEY_BYTES) {
                throw GeneralSecurityException("HPKE output is shorter than the X25519 encapsulation")
            }
            val encapsulatedKey = combined.copyOfRange(0, X25519_ENCAPSULATED_KEY_BYTES)
            val ciphertext = combined.copyOfRange(X25519_ENCAPSULATED_KEY_BYTES, combined.size)
            Arrays.fill(combined, 0)
            return WrappedKeyBytes(encapsulatedKey, ciphertext)
        } finally {
            Arrays.fill(plaintext, 0)
        }
    }

    fun unwrapContentKeyset(
        privateKeyset: KeysetHandle,
        encapsulatedKey: ByteArray,
        ciphertext: ByteArray,
        contextInfo: ByteArray,
    ): KeysetHandle {
        validateHpkePrivateKeyset(privateKeyset)
        if (encapsulatedKey.size != X25519_ENCAPSULATED_KEY_BYTES ||
            ciphertext.isEmpty() ||
            contextInfo.isEmpty() ||
            contextInfo.size > MAX_CONTEXT_BYTES
        ) {
            throw GeneralSecurityException("HPKE envelope dimensions are invalid")
        }
        val combined = ByteArray(encapsulatedKey.size + ciphertext.size)
        System.arraycopy(encapsulatedKey, 0, combined, 0, encapsulatedKey.size)
        System.arraycopy(ciphertext, 0, combined, encapsulatedKey.size, ciphertext.size)
        val plaintext = try {
            privateKeyset.getPrimitive(configuration, HybridDecrypt::class.java)
                .decrypt(combined, contextInfo)
        } finally {
            Arrays.fill(combined, 0)
        }
        try {
            val contentKeyset = TinkProtoKeysetFormat.parseKeyset(
                plaintext,
                InsecureSecretKeyAccess.get(),
                configuration,
            )
            validateConversationContentKeyset(contentKeyset)
            return contentKeyset
        } finally {
            Arrays.fill(plaintext, 0)
        }
    }

    fun encryptMessage(
        contentKeyset: KeysetHandle,
        plaintext: ByteArray,
        associatedData: ByteArray,
    ): ByteArray {
        validateConversationContentKeyset(contentKeyset)
        if (associatedData.isEmpty() || associatedData.size > MAX_CONTEXT_BYTES) {
            throw GeneralSecurityException("Message associated data is invalid")
        }
        return contentKeyset.getPrimitive(configuration, Aead::class.java)
            .encrypt(plaintext, associatedData)
    }

    fun decryptMessage(
        contentKeyset: KeysetHandle,
        ciphertext: ByteArray,
        associatedData: ByteArray,
    ): ByteArray {
        validateConversationContentKeyset(contentKeyset)
        if (associatedData.isEmpty() || associatedData.size > MAX_CONTEXT_BYTES) {
            throw GeneralSecurityException("Message associated data is invalid")
        }
        return contentKeyset.getPrimitive(configuration, Aead::class.java)
            .decrypt(ciphertext, associatedData)
    }

    private fun hpkeParameters(): HpkeParameters = HpkeParameters.builder()
        .setKemId(HpkeParameters.KemId.DHKEM_X25519_HKDF_SHA256)
        .setKdfId(HpkeParameters.KdfId.HKDF_SHA256)
        .setAeadId(HpkeParameters.AeadId.AES_128_GCM)
        .setVariant(HpkeParameters.Variant.NO_PREFIX)
        .build()

    private fun validateHpkeParameters(parameters: com.google.crypto.tink.Parameters) {
        val hpke = parameters as? HpkeParameters
            ?: throw GeneralSecurityException("Keyset is not an HPKE keyset")
        if (hpke.kemId != HpkeParameters.KemId.DHKEM_X25519_HKDF_SHA256 ||
            hpke.kdfId != HpkeParameters.KdfId.HKDF_SHA256 ||
            hpke.aeadId != HpkeParameters.AeadId.AES_128_GCM ||
            hpke.variant != HpkeParameters.Variant.NO_PREFIX
        ) {
            throw GeneralSecurityException("HPKE keyset does not match the v2 contract suite")
        }
    }
}

internal data class WrappedKeyBytes(
    val encapsulatedKey: ByteArray,
    val ciphertext: ByteArray,
)

internal data class ChatMessageAssociatedData(
    val conversationId: String,
    val messageId: String,
    val senderDeviceId: String,
    val schemaVersion: Int,
    val algorithm: String = "TINK_AES_256_GCM",
) {
    fun encode(): ByteArray = encodeFields(
        "glafira.chat.message.aad.v1",
        conversationId,
        messageId,
        senderDeviceId,
        schemaVersion.toString(),
        algorithm,
    )
}

internal fun encodeHpkeContext(
    conversationId: String,
    contentKeyId: String,
    recipientDeviceId: String,
    recipientDeviceKeyId: String,
    recipientDeviceKeyVersion: Int,
): ByteArray = encodeFields(
    "glafira.chat.key-envelope.v2",
    conversationId,
    contentKeyId,
    recipientDeviceId,
    recipientDeviceKeyId,
    recipientDeviceKeyVersion.toString(),
    "BASE",
    "DHKEM_X25519_HKDF_SHA256",
    "HKDF_SHA256",
    "AES_128_GCM",
)

private fun encodeFields(vararg values: String): ByteArray {
    val output = ByteArrayOutputStream()
    DataOutputStream(output).use { data ->
        data.writeInt(1)
        data.writeInt(values.size)
        values.forEach { value ->
            require(value.isNotBlank() && value.length <= 256) { "Associated-data field is invalid" }
            val bytes = value.toByteArray(StandardCharsets.UTF_8)
            data.writeInt(bytes.size)
            data.write(bytes)
        }
    }
    return output.toByteArray()
}
