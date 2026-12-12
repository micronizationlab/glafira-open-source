package com.glafira.mobile.bridge

import org.junit.Assert.assertEquals
import org.junit.Test

class DeviceIdentityAlgorithmTest {
    @Test
    fun api33And34UseEcCurveGeneratorWhileApi35UsesDedicatedEd25519() {
        assertEquals("EC", ed25519KeyGenerationAlgorithm(33))
        assertEquals("EC", ed25519KeyGenerationAlgorithm(34))
        assertEquals("Ed25519", ed25519KeyGenerationAlgorithm(35))
    }
}
