package com.glafira.mobile.bridge

import android.content.Context
import android.os.Build
import android.security.KeyStoreException as AndroidKeyStoreException
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.GeneralSecurityException
import java.security.InvalidAlgorithmParameterException
import java.security.InvalidKeyException
import java.security.NoSuchAlgorithmException
import java.security.NoSuchProviderException
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.Signature
import java.security.UnrecoverableKeyException
import java.security.spec.ECGenParameterSpec
import java.util.Base64
import java.util.UUID

data class DeviceIdentity(
    val installationId: String,
    /** Standard Base64 encoding of the 32-byte raw Ed25519 public key expected by Core Lite. */
    val publicKeyBase64: String,
)

sealed class DeviceIdentityException(message: String, cause: Throwable? = null) :
    Exception(message, cause) {
    class Unsupported(message: String, cause: Throwable? = null) : DeviceIdentityException(message, cause)
    class ReEnrollmentRequired(message: String, cause: Throwable? = null) : DeviceIdentityException(message, cause)
    class StorageFailure(message: String, cause: Throwable? = null) : DeviceIdentityException(message, cause)
}

/**
 * Per-installation Ed25519 identity backed by Android Keystore.
 *
 * The private key is never serialized or returned to callers. Call this API from
 * a worker thread: Keystore operations can block and must not run on the UI thread.
 */
class DeviceIdentityStore(
    context: Context,
    private val keyStoreProvider: String = KEYSTORE_PROVIDER,
) : DeviceIdentityProvider {
    private val preferences = context.applicationContext.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)

    @Throws(DeviceIdentityException::class)
    override fun getOrCreateIdentity(): DeviceIdentity = synchronized(processLock) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            throw DeviceIdentityException.Unsupported("Ed25519 Android Keystore identity requires Android 13 or later")
        }
        try {
            val keyStore = loadKeyStore()
            val hasKey = keyStore.containsAlias(KEY_ALIAS)
            val installationId = preferences.getString(INSTALLATION_ID_KEY, null)
            if (hasKey && installationId != null) {
                return@synchronized readIdentity(keyStore, installationId)
            }
            if (hasKey || installationId != null) {
                throw DeviceIdentityException.ReEnrollmentRequired(
                    "The device identity is incomplete; owner-authorized re-enrollment is required"
                )
            }

            // Android 13/14 Keystore providers expose Ed25519 through the EC
            // generator and the ed25519 curve name. Android 15 adds a dedicated
            // Ed25519 generator; select by platform API rather than assuming it
            // exists on every device that satisfies the Android 13 minimum.
            val generatorAlgorithm = ed25519KeyGenerationAlgorithm(Build.VERSION.SDK_INT)
            val generator = KeyPairGenerator.getInstance(generatorAlgorithm, keyStoreProvider)
            val parametersBuilder = KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_SIGN or KeyProperties.PURPOSE_VERIFY,
            ).setDigests(KeyProperties.DIGEST_NONE)
            if (generatorAlgorithm == EC_ALGORITHM) {
                parametersBuilder.setAlgorithmParameterSpec(ECGenParameterSpec(ED25519_CURVE))
            }
            val parameters = parametersBuilder.build()
            generator.initialize(parameters)
            val pair = generator.generateKeyPair()
            if (pair.private.encoded != null) {
                keyStore.deleteEntry(KEY_ALIAS)
                throw DeviceIdentityException.Unsupported("Android Keystore returned an exportable Ed25519 private key")
            }
            val id = UUID.randomUUID().toString()
            val identity = try {
                // Verify that this platform can retrieve the newly generated key by alias
                // before committing the installation ID. Some Android 13 builds have
                // reported Ed25519 Keystore alias-retrieval failures.
                readIdentity(keyStore, id)
            } catch (error: Exception) {
                keyStore.deleteEntry(KEY_ALIAS)
                throw error
            }
            if (!preferences.edit().putString(INSTALLATION_ID_KEY, id).commit()) {
                keyStore.deleteEntry(KEY_ALIAS)
                throw DeviceIdentityException.StorageFailure("Unable to persist the device installation identifier")
            }
            identity
        } catch (error: DeviceIdentityException) {
            throw error
        } catch (error: NoSuchAlgorithmException) {
            throw DeviceIdentityException.Unsupported(
                "This device or Keystore provider does not support the required Ed25519 algorithm",
                error,
            )
        } catch (error: NoSuchProviderException) {
            throw DeviceIdentityException.Unsupported(
                "The required Android Keystore provider is unavailable",
                error,
            )
        } catch (error: InvalidAlgorithmParameterException) {
            throw DeviceIdentityException.Unsupported(
                "The Android Keystore provider rejected the Ed25519 key parameters",
                error,
            )
        } catch (error: UnrecoverableKeyException) {
            throw classifyDeviceSigningFailure(error)
        } catch (error: Exception) {
            throw DeviceIdentityException.StorageFailure(
                "Unable to access or persist the Android Keystore device identity",
                error,
            )
        }
    }

    @Throws(DeviceIdentityException::class)
    override fun sign(challenge: ByteArray): ByteArray = synchronized(processLock) {
        require(challenge.isNotEmpty()) { "Signing challenge must not be empty" }
        val identity = getOrCreateIdentity()
        try {
            val keyStore = loadKeyStore()
            val privateKey = keyStore.getKey(KEY_ALIAS, null) as? PrivateKey
                ?: throw DeviceIdentityException.ReEnrollmentRequired("Device signing key is unavailable")
            if (privateKey.encoded != null) {
                throw DeviceIdentityException.Unsupported("Device signing key is unexpectedly exportable")
            }
            val signer = Signature.getInstance(ED25519)
            signer.initSign(privateKey)
            signer.update(challenge)
            signer.sign()
        } catch (error: DeviceIdentityException) {
            throw error
        } catch (error: Exception) {
            throw classifyDeviceSigningFailure(error)
        }
    }

    /** Explicit local identity removal. The next creation is a new enrollment identity. */
    @Throws(DeviceIdentityException::class)
    fun deleteForReEnrollment() = synchronized(processLock) {
        try {
            val keyStore = loadKeyStore()
            keyStore.deleteEntry(KEY_ALIAS)
            if (!preferences.edit().remove(INSTALLATION_ID_KEY).commit()) {
                throw DeviceIdentityException.StorageFailure("Unable to clear the local installation identifier")
            }
        } catch (error: DeviceIdentityException) {
            throw error
        } catch (error: Exception) {
            throw DeviceIdentityException.StorageFailure("Unable to remove the local device identity", error)
        }
    }

    private fun loadKeyStore(): KeyStore {
        val keyStore = try {
            KeyStore.getInstance(keyStoreProvider)
        } catch (error: Exception) {
            throw DeviceIdentityException.Unsupported(
                "The required Android Keystore provider is unavailable",
                error,
            )
        }
        try {
            keyStore.load(null)
        } catch (error: Exception) {
            throw DeviceIdentityException.StorageFailure(
                "Unable to load the Android Keystore",
                error,
            )
        }
        return keyStore
    }

    private fun readIdentity(keyStore: KeyStore, installationId: String): DeviceIdentity {
        val certificate = keyStore.getCertificate(KEY_ALIAS)
            ?: throw DeviceIdentityException.ReEnrollmentRequired("Device identity certificate is missing")
        val publicKey = certificate.publicKey
        val encoded = publicKey.encoded
            ?: throw DeviceIdentityException.Unsupported("Keystore did not expose the public key encoding")
        if (encoded.size != ED25519_SPKI_PREFIX.size + RAW_PUBLIC_KEY_BYTES ||
            !encoded.copyOfRange(0, ED25519_SPKI_PREFIX.size).contentEquals(ED25519_SPKI_PREFIX)
        ) {
            throw DeviceIdentityException.Unsupported("Keystore returned an unexpected Ed25519 public-key encoding")
        }
        val privateKey = keyStore.getKey(KEY_ALIAS, null) as? PrivateKey
            ?: throw DeviceIdentityException.ReEnrollmentRequired("Device private key is missing")
        if (privateKey.encoded != null) {
            throw DeviceIdentityException.Unsupported("Device private key is exportable")
        }
        val rawPublicKey = encoded.copyOfRange(ED25519_SPKI_PREFIX.size, encoded.size)
        return DeviceIdentity(installationId, Base64.getEncoder().encodeToString(rawPublicKey))
    }

    companion object {
        private val processLock = Any()
        private const val PREFERENCES = "glafira_device_identity"
        private const val INSTALLATION_ID_KEY = "installation_id"
        private const val KEY_ALIAS = "glafira.device.identity.ed25519.v1"
        private const val KEYSTORE_PROVIDER = "AndroidKeyStore"
        private const val ED25519 = "Ed25519"
        private const val EC_ALGORITHM = "EC"
        private const val ED25519_CURVE = "ed25519"
        private const val RAW_PUBLIC_KEY_BYTES = 32
        private val ED25519_SPKI_PREFIX = byteArrayOf(
            0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65, 0x70, 0x03, 0x21, 0x00,
        )
    }
}


/** Keep permanent key invalidation distinct from retryable Keystore/provider failures. */
internal fun classifyDeviceSigningFailure(
    error: Exception,
    transientKeystoreFailure: Boolean = hasTransientAndroidKeystoreCause(error),
    unsupportedKeystoreFailure: Boolean = hasUnsupportedAndroidKeystoreCause(error),
): DeviceIdentityException {
    if (transientKeystoreFailure) {
        return DeviceIdentityException.StorageFailure(
            "A transient Android Keystore/KeyMint failure interrupted device signing",
            error,
        )
    }
    if (unsupportedKeystoreFailure) {
        return DeviceIdentityException.Unsupported(
            "The Android Keystore does not support the requested signing algorithm or parameters",
            error,
        )
    }
    return when (error) {
        is InvalidKeyException, is UnrecoverableKeyException ->
            DeviceIdentityException.ReEnrollmentRequired(
                "The device signing key is invalid or cannot be recovered; owner-authorized re-enrollment is required",
                error,
            )
        is NoSuchAlgorithmException ->
            DeviceIdentityException.Unsupported("The required Ed25519 signing algorithm is unavailable", error)
        else ->
            DeviceIdentityException.StorageFailure("A temporary Android Keystore signing operation failed", error)
    }
}

private fun hasTransientAndroidKeystoreCause(error: Throwable): Boolean {
    if (Build.VERSION.SDK_INT < 33) return false
    var current: Throwable? = error
    repeat(8) {
        val cause = current ?: return false
        if (cause is AndroidKeyStoreException && cause.isTransientFailure) return true
        current = cause.cause
    }
    return false
}

private fun hasUnsupportedAndroidKeystoreCause(error: Throwable): Boolean {
    if (Build.VERSION.SDK_INT < 33) return false
    var current: Throwable? = error
    repeat(8) {
        val cause = current ?: return false
        if (cause is AndroidKeyStoreException) {
            if (isUnsupportedAndroidKeystoreErrorCode(cause.numericErrorCode)) return true
        }
        current = cause.cause
    }
    return false
}

internal fun isUnsupportedAndroidKeystoreErrorCode(code: Int): Boolean =
    code == AndroidKeyStoreException.ERROR_UNIMPLEMENTED ||
        code == AndroidKeyStoreException.ERROR_INCORRECT_USAGE


/** API 33/34 Android Keystore lacks the dedicated Ed25519 JCA generator. */
internal fun ed25519KeyGenerationAlgorithm(sdkInt: Int): String =
    if (sdkInt >= 35) "Ed25519" else "EC"
