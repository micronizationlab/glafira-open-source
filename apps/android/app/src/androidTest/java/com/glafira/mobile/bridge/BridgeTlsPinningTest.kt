package com.glafira.mobile.bridge

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.math.BigInteger
import java.security.MessageDigest
import java.security.Principal
import java.security.PublicKey
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.Date
import org.junit.runner.RunWith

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
    fun createsTlsSocketFactoryForValidFingerprint() {
        val manager = BridgeTlsPinning.socketFactory("00".repeat(32))
        // Creating the factory validates the pin and installs a strict trust manager.
        assertEquals(false, manager.supportedCipherSuites.isEmpty())
    }

    @Test
    fun rejectsLeafCertificateWhenSha256PinDoesNotMatch() {
        val certificate = FakeCertificate(byteArrayOf(1, 2, 3, 4))
        val trustManager = BridgeTlsPinning.pinnedTrustManager("00".repeat(32))

        assertThrows(CertificateException::class.java) {
            trustManager.checkServerTrusted(arrayOf(certificate), "RSA")
        }
    }

    @Test
    fun acceptsLeafCertificateOnlyForItsExactSha256Pin() {
        val certificate = FakeCertificate(byteArrayOf(9, 8, 7, 6))
        val digest = MessageDigest.getInstance("SHA-256").digest(certificate.encoded)
        val fingerprint = digest.joinToString("") { "%02x".format(it) }
        BridgeTlsPinning.pinnedTrustManager(fingerprint)
            .checkServerTrusted(arrayOf(certificate), "RSA")
    }

    private class FakeCertificate(private val der: ByteArray) : X509Certificate() {
        override fun checkValidity() = Unit
        override fun checkValidity(date: Date) = Unit
        override fun getVersion(): Int = 3
        override fun getSerialNumber(): BigInteger = BigInteger.ONE
        override fun getIssuerDN(): Principal = Principal { "CN=issuer" }
        override fun getSubjectDN(): Principal = Principal { "CN=bridge" }
        override fun getNotBefore(): Date = Date(0)
        override fun getNotAfter(): Date = Date(Long.MAX_VALUE)
        override fun getTBSCertificate(): ByteArray = der.copyOf()
        override fun getSignature(): ByteArray = byteArrayOf()
        override fun getSigAlgName(): String = "Ed25519"
        override fun getSigAlgOID(): String = "1.3.101.112"
        override fun getSigAlgParams(): ByteArray? = null
        override fun getIssuerUniqueID(): BooleanArray? = null
        override fun getSubjectUniqueID(): BooleanArray? = null
        override fun getKeyUsage(): BooleanArray? = null
        override fun getBasicConstraints(): Int = -1
        override fun getEncoded(): ByteArray = der.copyOf()
        override fun verify(key: PublicKey) = Unit
        override fun verify(key: PublicKey, sigProvider: String) = Unit
        override fun toString(): String = "Fake Bridge certificate"
        override fun getPublicKey(): PublicKey = throw UnsupportedOperationException()
        override fun hasUnsupportedCriticalExtension(): Boolean = false
        override fun getCriticalExtensionOIDs(): MutableSet<String>? = null
        override fun getNonCriticalExtensionOIDs(): MutableSet<String>? = null
        override fun getExtensionValue(oid: String): ByteArray? = null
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
