package com.glafira.mobile.bridge

import android.security.KeyStoreException as AndroidKeyStoreException
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.security.InvalidKeyException
import java.security.KeyStoreException
import java.security.ProviderException
import java.security.UnrecoverableKeyException

class DeviceIdentityFailureClassificationTest {
    @Test
    fun transientKeyMintCauseOverridesInvalidKeyClassification() {
        val classified = classifyDeviceSigningFailure(
            InvalidKeyException("temporary KeyMint service error"),
            transientKeystoreFailure = true,
        )
        assertTrue(classified is DeviceIdentityException.StorageFailure)
    }

    @Test
    fun transientKeyMintCauseOverridesUnrecoverableKeyClassification() {
        val classified = classifyDeviceSigningFailure(
            UnrecoverableKeyException("temporary KeyMint service error"),
            transientKeystoreFailure = true,
        )
        assertTrue(classified is DeviceIdentityException.StorageFailure)
    }

    @Test
    fun unsupportedKeystoreErrorCodesAreNotRetryable() {
        assertTrue(isUnsupportedAndroidKeystoreErrorCode(AndroidKeyStoreException.ERROR_UNIMPLEMENTED))
        assertTrue(isUnsupportedAndroidKeystoreErrorCode(AndroidKeyStoreException.ERROR_INCORRECT_USAGE))
        assertFalse(isUnsupportedAndroidKeystoreErrorCode(AndroidKeyStoreException.ERROR_INTERNAL_SYSTEM_ERROR))
    }

    @Test
    fun unsupportedProviderFailureMapsToUnsupported() {
        val error = ProviderException(
            "Keystore provider rejected Ed25519",
            KeyStoreException("unsupported algorithm"),
        )
        val classified = classifyDeviceSigningFailure(
            error,
            transientKeystoreFailure = false,
            unsupportedKeystoreFailure = true,
        )
        assertTrue(classified is DeviceIdentityException.Unsupported)
    }

    @Test
    fun permanentInvalidKeyStillRequiresOwnerReEnrollment() {
        val classified = classifyDeviceSigningFailure(
            InvalidKeyException("permanently invalidated key"),
            transientKeystoreFailure = false,
        )
        assertTrue(classified is DeviceIdentityException.ReEnrollmentRequired)
    }
}
