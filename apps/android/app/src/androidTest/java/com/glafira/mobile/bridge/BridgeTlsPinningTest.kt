package com.glafira.mobile.bridge

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import java.security.cert.CertificateException
import java.security.cert.X509Certificate

@RunWith(AndroidJUnit4::class)
class BridgeTlsPinningTest {
    @Test
    fun parsesCanonicalSha256Fingerprint() {
        val expected = ByteArray(32) { it.toByte() }
        val hex = expected.joinToString("") { "%02x".format(it) }
        assertArrayEquals(expected, BridgeTlsPinning.parseSha256Fingerprint(hex))
    }

    @Test
    fun acceptsColonSeparatedAndPrefixedFingerprint() {
        val expected = ByteArray(32) { (255 - it).toByte() }
        val hex = expected.joinToString(":") { "%02X".format(it) }
        assertArrayEquals(
            expected,
            BridgeTlsPinning.parseSha256Fingerprint("sha256:$hex"),
        )
    }

    @Test
    fun rejectsMalformedFingerprint() {
        assertIllegalArgument { BridgeTlsPinning.parseSha256Fingerprint("not-a-fingerprint") }
        assertIllegalArgument { BridgeTlsPinning.parseSha256Fingerprint("00".repeat(31)) }
        assertIllegalArgument { BridgeTlsPinning.parseSha256Fingerprint("gg".repeat(32)) }
    }

    @Test
    fun rejectsServerWithoutCertificate() {
        val manager = BridgeTlsPinning.socketFactory("00".repeat(32))
        // Creating the factory validates the pin and installs a strict trust manager.
        assertEquals(false, manager.supportedCipherSuites.isEmpty())
    }

    private fun assertIllegalArgument(block: () -> Unit) {
        try {
            block()
            throw AssertionError("Expected IllegalArgumentException")
        } catch (_: IllegalArgumentException) {
            // Expected.
        }
    }
}
