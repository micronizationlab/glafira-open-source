package com.glafira.mobile.bridge

import org.junit.Assert.assertTrue
import org.junit.Test
import java.security.InvalidKeyException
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
    fun permanentInvalidKeyStillRequiresOwnerReEnrollment() {
        val classified = classifyDeviceSigningFailure(
            InvalidKeyException("permanently invalidated key"),
            transientKeystoreFailure = false,
        )
        assertTrue(classified is DeviceIdentityException.ReEnrollmentRequired)
    }
}
