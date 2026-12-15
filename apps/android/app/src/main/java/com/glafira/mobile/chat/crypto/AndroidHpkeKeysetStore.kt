package com.glafira.mobile.chat.crypto

import android.content.Context
import android.util.AtomicFile
import com.google.crypto.tink.KeysetHandle
import com.google.crypto.tink.TinkProtoKeysetFormat
import com.google.crypto.tink.integration.android.AndroidKeystore
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.security.GeneralSecurityException
import java.security.MessageDigest

/**
 * Stores local HPKE private keysets only as Tink-encrypted protobuf bytes under noBackupFilesDir.
 *
 * The wrapping AES-256-GCM key is non-exportable and held by Android Keystore. If either the
 * protected file or its Keystore key is missing/invalidated, loading fails closed; this class
 * never falls back to cleartext keyset storage or silently creates a replacement identity.
 */
class AndroidHpkeKeysetStore(context: Context) {
    data class StoredDeviceKey(
        val keyId: String,
        val keyVersion: Int,
        internal val privateKeyset: KeysetHandle,
        val publicKeyset: ByteArray,
    )

    private val noBackupRoot = context.noBackupFilesDir.canonicalFile
    private val root = File(noBackupRoot, "glafira/chat-crypto")
    private val lock = GLOBAL_LOCK

    @Throws(GeneralSecurityException::class, IOException::class)
    fun create(keyId: String, keyVersion: Int): StoredDeviceKey = synchronized(lock) {
        validateIdentity(keyId, keyVersion)
        ensureDirectory()
        val alias = keystoreAlias(keyId, keyVersion)
        val atomic = atomicFile(keyId, keyVersion)
        val backup = File(atomic.baseFile.path + ".bak")
        val provisioning = provisioningMarker(keyId, keyVersion)
        if (atomic.baseFile.exists() || backup.exists()) {
            throw GeneralSecurityException("Device HPKE key version already exists")
        }
        // The durable marker is written before the Keystore alias. If Android kills
        // the process between alias creation and AtomicFile.finishWrite, the next
        // create() can identify and clean up only this incomplete provisioning.
        if (provisioning.exists()) {
            if (AndroidKeystore.hasKey(alias)) AndroidKeystore.deleteKey(alias)
            if (!provisioning.delete()) {
                throw IOException("Unable to clear interrupted HPKE provisioning marker")
            }
        } else if (AndroidKeystore.hasKey(alias)) {
            throw GeneralSecurityException("Orphaned Keystore alias requires explicit recovery")
        }

        try {
            FileOutputStream(provisioning).use { marker ->
                marker.write("provisioning".toByteArray(Charsets.US_ASCII))
                marker.fd.sync()
            }
            AndroidKeystore.generateNewAes256GcmKey(alias)
            val generated = TinkChatCrypto.generateDeviceKeypair()
            val encrypted = TinkProtoKeysetFormat.serializeEncryptedKeyset(
                generated.privateKeyset,
                AndroidKeystore.getAead(alias),
                persistenceAssociatedData(keyId, keyVersion),
            )
            val stream = atomic.startWrite()
            try {
                stream.write(encrypted)
                atomic.finishWrite(stream)
            } catch (error: Throwable) {
                atomic.failWrite(stream)
                throw error
            } finally {
                encrypted.fill(0)
            }
            // Do not return a usable identity until the exact bytes written by
            // AtomicFile.finishWrite can be reloaded and authenticated by Keystore.
            val persisted = load(keyId, keyVersion)
            if (!MessageDigest.isEqual(generated.publicKeyset, persisted.publicKeyset)) {
                throw GeneralSecurityException("Persisted HPKE keyset does not match generated identity")
            }
            if (!provisioning.delete()) {
                throw IOException("Unable to finalize HPKE provisioning marker")
            }
            persisted
        } catch (error: Throwable) {
            runCatching { atomic.delete() }
            runCatching { AndroidKeystore.deleteKey(alias) }
            runCatching { provisioning.delete() }
            throw error
        }
    }

    @Throws(GeneralSecurityException::class, IOException::class)
    fun load(keyId: String, keyVersion: Int): StoredDeviceKey = synchronized(lock) {
        validateIdentity(keyId, keyVersion)
        ensureDirectory()
        val alias = keystoreAlias(keyId, keyVersion)
        if (!AndroidKeystore.hasKey(alias)) {
            throw GeneralSecurityException("Protected device HPKE key is unavailable")
        }

        val atomic = atomicFile(keyId, keyVersion)
        val encrypted = try {
            atomic.openRead().use { it.readBytes() }
        } catch (error: IOException) {
            throw GeneralSecurityException("Protected device HPKE keyset is unavailable", error)
        }
        if (encrypted.isEmpty() || encrypted.size > MAX_ENCRYPTED_KEYSET_BYTES) {
            encrypted.fill(0)
            throw GeneralSecurityException("Protected device HPKE keyset is invalid")
        }

        try {
            val privateKeyset = TinkProtoKeysetFormat.parseEncryptedKeyset(
                encrypted,
                AndroidKeystore.getAead(alias),
                persistenceAssociatedData(keyId, keyVersion),
            )
            StoredDeviceKey(
                keyId = keyId,
                keyVersion = keyVersion,
                privateKeyset = privateKeyset,
                publicKeyset = TinkChatCrypto.serializePublicKeyset(privateKeyset),
            )
        } finally {
            encrypted.fill(0)
        }
    }

    private fun ensureDirectory() {
        if (!root.exists() && !root.mkdirs()) {
            throw IOException("Unable to create protected chat key directory")
        }
        val canonicalRoot = root.canonicalFile
        val rootPrefix = noBackupRoot.path + File.separator
        if (
            !canonicalRoot.isDirectory ||
            !canonicalRoot.path.startsWith(rootPrefix) ||
            root.absoluteFile != canonicalRoot
        ) {
            throw IOException("Protected chat key directory is not a trusted directory")
        }
    }

    private fun keyFile(keyId: String, keyVersion: Int): File =
        File(root, "hpke-${keyDigest(keyId)}-v$keyVersion.tink")

    private fun provisioningMarker(keyId: String, keyVersion: Int): File =
        File(root, "hpke-${keyDigest(keyId)}-v$keyVersion.provisioning")

    private fun atomicFile(keyId: String, keyVersion: Int): AtomicFile {
        val file = keyFile(keyId, keyVersion)
        val canonical = file.canonicalFile
        if (canonical != file.absoluteFile || canonical.parentFile != root.canonicalFile) {
            throw IOException("Protected chat keyset path is not trusted")
        }
        return AtomicFile(file)
    }

    private fun keystoreAlias(keyId: String, keyVersion: Int): String =
        "glafira.chat.hpke.v$keyVersion.${keyDigest(keyId).take(24)}"

    private fun persistenceAssociatedData(keyId: String, keyVersion: Int): ByteArray =
        TinkChatCrypto.Context.privateKeysetStorage(keyId, keyVersion)

    private fun keyDigest(keyId: String): String =
        MessageDigest.getInstance("SHA-256")
            .digest(keyId.toByteArray(Charsets.UTF_8))
            .joinToString("") { "%02x".format(it) }

    private fun validateIdentity(keyId: String, keyVersion: Int) {
        require(keyId.matches(Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$"))) {
            "keyId is invalid"
        }
        require(keyVersion > 0) { "keyVersion must be positive" }
    }

    companion object {
        private const val MAX_ENCRYPTED_KEYSET_BYTES = 64 * 1024
        private val GLOBAL_LOCK = Any()
    }
}
