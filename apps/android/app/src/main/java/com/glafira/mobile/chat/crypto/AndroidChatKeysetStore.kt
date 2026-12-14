package com.glafira.mobile.chat.crypto

import android.content.Context
import android.util.AtomicFile
import com.google.crypto.tink.Aead
import com.google.crypto.tink.KeysetHandle
import com.google.crypto.tink.TinkProtoKeysetFormat
import com.google.crypto.tink.config.TinkConfig2026
import com.google.crypto.tink.integration.android.AndroidKeystore
import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.nio.charset.StandardCharsets
import java.security.GeneralSecurityException
import java.security.MessageDigest
import java.util.Arrays

internal class AndroidChatKeysetStore(
    context: Context,
    private val deviceId: String,
) {
    private val directory = File(context.applicationContext.noBackupFilesDir, "glafira-chat-crypto")
    private val deviceHash = stableHash(deviceId).take(24)
    private val masterAlias = "glafira.chat.master.v1.$deviceHash"
    private val configuration = TinkConfig2026.get()

    init {
        requireIdentifier(deviceId, "deviceId")
        if (!directory.exists() && !directory.mkdirs()) {
            throw IOException("Cannot create private chat keyset directory")
        }
        if (!directory.isDirectory) {
            throw IOException("Private chat keyset path is not a directory")
        }
    }

    fun loadOrCreateDeviceHpkePrivateKeyset(keyVersion: Int): KeysetHandle =
        synchronized(PROCESS_LOCK) {
            require(keyVersion >= 1) { "keyVersion must be positive" }
            val file = File(directory, "device-hpke-$deviceHash-v$keyVersion.keyset")
            loadOrCreateEncrypted(file, keysetAad("device-hpke-private", deviceId, "", "", keyVersion)) {
                ChatCryptoPrimitives.newDeviceHpkePrivateKeyset()
            }.also(ChatCryptoPrimitives::validateHpkePrivateKeyset)
        }

    fun loadDeviceHpkePrivateKeyset(keyVersion: Int): KeysetHandle =
        synchronized(PROCESS_LOCK) {
            require(keyVersion >= 1) { "keyVersion must be positive" }
            val file = File(directory, "device-hpke-$deviceHash-v$keyVersion.keyset")
            if (!file.exists() && !File(file.path + ".bak").exists()) {
                throw KeysetNotFoundException("Device HPKE private keyset version is not present")
            }
            val encrypted = readAtomically(file)
            try {
                TinkProtoKeysetFormat.parseEncryptedKeyset(
                    encrypted,
                    masterAeadForExisting(),
                    keysetAad("device-hpke-private", deviceId, "", "", keyVersion),
                    configuration,
                ).also(ChatCryptoPrimitives::validateHpkePrivateKeyset)
            } finally {
                Arrays.fill(encrypted, 0)
            }
        }

    fun createConversationContentKeyset(
        conversationId: String,
        contentKeyId: String,
    ): KeysetHandle = synchronized(PROCESS_LOCK) {
        requireIdentifier(conversationId, "conversationId")
        requireIdentifier(contentKeyId, "contentKeyId")
        val file = conversationFile(conversationId, contentKeyId)
        if (file.exists() || File(file.path + ".bak").exists()) {
            throw KeysetAlreadyExistsException("Conversation content key ID already exists")
        }
        val aead = masterAeadForCreate()
        val handle = ChatCryptoPrimitives.newConversationContentKeyset()
        val encrypted = TinkProtoKeysetFormat.serializeEncryptedKeyset(
            handle,
            aead,
            keysetAad("conversation-content", deviceId, conversationId, contentKeyId, 1),
            configuration,
        )
        writeAtomically(file, encrypted)
        handle
    }

    fun importConversationContentKeyset(
        conversationId: String,
        contentKeyId: String,
        handle: KeysetHandle,
    ) = synchronized(PROCESS_LOCK) {
        requireIdentifier(conversationId, "conversationId")
        requireIdentifier(contentKeyId, "contentKeyId")
        ChatCryptoPrimitives.validateConversationContentKeyset(handle)
        val file = conversationFile(conversationId, contentKeyId)
        if (file.exists() || File(file.path + ".bak").exists()) {
            throw KeysetAlreadyExistsException("Conversation content key ID already exists")
        }
        val encrypted = TinkProtoKeysetFormat.serializeEncryptedKeyset(
            handle,
            masterAeadForCreate(),
            keysetAad("conversation-content", deviceId, conversationId, contentKeyId, 1),
            configuration,
        )
        writeAtomically(file, encrypted)
    }

    fun loadConversationContentKeyset(
        conversationId: String,
        contentKeyId: String,
    ): KeysetHandle = synchronized(PROCESS_LOCK) {
        requireIdentifier(conversationId, "conversationId")
        requireIdentifier(contentKeyId, "contentKeyId")
        val file = conversationFile(conversationId, contentKeyId)
        if (!file.exists() && !File(file.path + ".bak").exists()) {
            throw KeysetNotFoundException("Conversation content keyset does not exist")
        }
        val encrypted = readAtomically(file)
        try {
            val handle = TinkProtoKeysetFormat.parseEncryptedKeyset(
                encrypted,
                masterAeadForExisting(),
                keysetAad("conversation-content", deviceId, conversationId, contentKeyId, 1),
                configuration,
            )
            ChatCryptoPrimitives.validateConversationContentKeyset(handle)
            handle
        } finally {
            Arrays.fill(encrypted, 0)
        }
    }

    internal fun masterAliasForTest(): String = masterAlias

    internal fun deviceKeysetFileForTest(keyVersion: Int): File =
        File(directory, "device-hpke-$deviceHash-v$keyVersion.keyset")

    internal fun keysetFileForTest(conversationId: String, contentKeyId: String): File =
        conversationFile(conversationId, contentKeyId)

    private fun loadOrCreateEncrypted(
        file: File,
        associatedData: ByteArray,
        create: () -> KeysetHandle,
    ): KeysetHandle {
        if (file.exists() || File(file.path + ".bak").exists()) {
            val encrypted = readAtomically(file)
            try {
                return TinkProtoKeysetFormat.parseEncryptedKeyset(
                    encrypted,
                    masterAeadForExisting(),
                    associatedData,
                    configuration,
                )
            } finally {
                Arrays.fill(encrypted, 0)
            }
        }
        val aead = masterAeadForCreate()
        val handle = create()
        val encrypted = TinkProtoKeysetFormat.serializeEncryptedKeyset(
            handle, aead, associatedData, configuration,
        )
        writeAtomically(file, encrypted)
        return handle
    }

    private fun masterAeadForExisting(): Aead {
        if (!AndroidKeystore.hasKey(masterAlias)) {
            throw MissingKeystoreMasterKeyException(
                "Android Keystore key is missing; encrypted chat keysets are preserved and re-enrollment is required"
            )
        }
        return AndroidKeystore.getAead(masterAlias)
    }

    private fun masterAeadForCreate(): Aead {
        if (!AndroidKeystore.hasKey(masterAlias)) {
            if (hasAnyKeysetArtifacts()) {
                throw MissingKeystoreMasterKeyException(
                    "Android Keystore key is missing while encrypted chat keysets exist; refusing replacement"
                )
            }
            AndroidKeystore.generateNewAes256GcmKey(masterAlias)
        }
        return AndroidKeystore.getAead(masterAlias)
    }

    private fun hasAnyKeysetArtifacts(): Boolean =
        directory.listFiles()?.any {
            it.name.endsWith(".keyset") || it.name.endsWith(".keyset.bak") || it.name.endsWith(".keyset.new")
        } == true

    private fun conversationFile(conversationId: String, contentKeyId: String): File =
        File(
            directory,
            "conversation-${stableHash(conversationId).take(24)}-${stableHash(contentKeyId).take(24)}.keyset",
        )

    private fun writeAtomically(file: File, encrypted: ByteArray) {
        if (encrypted.isEmpty() || encrypted.size > MAX_KEYSET_BYTES) {
            throw IOException("Encrypted keyset size is invalid")
        }
        val atomic = AtomicFile(file)
        var stream: FileOutputStream? = null
        try {
            stream = atomic.startWrite()
            stream.write(encrypted)
            stream.fd.sync()
            atomic.finishWrite(stream)
            stream = null
        } catch (error: Exception) {
            if (stream != null) {
                atomic.failWrite(stream)
            }
            throw error
        } finally {
            Arrays.fill(encrypted, 0)
        }
    }

    private fun readAtomically(file: File): ByteArray {
        val atomic = AtomicFile(file)
        return atomic.openRead().use { input ->
            input.readBounded(MAX_KEYSET_BYTES).also { bytes ->
                if (bytes.isEmpty()) {
                    Arrays.fill(bytes, 0)
                    throw IOException("Encrypted keyset file is empty")
                }
            }
        }
    }

    private fun keysetAad(
        purpose: String,
        device: String,
        conversation: String,
        keyId: String,
        version: Int,
    ): ByteArray {
        val output = ByteArrayOutputStream()
        DataOutputStream(output).use { data ->
            data.writeInt(1)
            data.writeInt(5)
            listOf(purpose, device, conversation, keyId, version.toString()).forEach { value ->
                val bytes = value.toByteArray(StandardCharsets.UTF_8)
                data.writeInt(bytes.size)
                data.write(bytes)
            }
        }
        return output.toByteArray()
    }

    private fun stableHash(value: String): String =
        MessageDigest.getInstance("SHA-256")
            .digest(value.toByteArray(StandardCharsets.UTF_8))
            .joinToString("") { byte -> "%02x".format(byte.toInt() and 0xff) }

    private fun requireIdentifier(value: String, name: String) {
        require(value.isNotBlank() && value.length <= 128) { "$name is invalid" }
    }

    private fun java.io.InputStream.readBounded(maxBytes: Int): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        var total = 0
        while (true) {
            val count = read(buffer)
            if (count < 0) break
            total += count
            if (total > maxBytes) throw IOException("Encrypted keyset exceeds size limit")
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    private companion object {
        const val MAX_KEYSET_BYTES = 1_048_576
        val PROCESS_LOCK = Any()
    }
}

internal class MissingKeystoreMasterKeyException(message: String) : GeneralSecurityException(message)
internal class KeysetAlreadyExistsException(message: String) : GeneralSecurityException(message)
internal class KeysetNotFoundException(message: String) : GeneralSecurityException(message)
