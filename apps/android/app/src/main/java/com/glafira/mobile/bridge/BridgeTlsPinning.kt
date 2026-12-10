package com.glafira.mobile.bridge

import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Locale
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLSocketFactory
import javax.net.ssl.X509TrustManager
import java.security.cert.CertificateException
import java.security.cert.X509Certificate

/**
 * Creates a TLS socket factory pinned to the SHA-256 fingerprint of the
 * Bridge server leaf certificate supplied during owner-confirmed pairing.
 *
 * The default HTTPS hostname verifier is deliberately left untouched by
 * [configure]. The certificate must therefore also be valid for the host
 * used in the Bridge URL.
 */
object BridgeTlsPinning {
    /**
     * Normalize a SHA-256 certificate fingerprint to exactly 32 bytes.
     * Hexadecimal input may contain colon separators.
     */
    fun parseSha256Fingerprint(fingerprint: String): ByteArray {
        val normalized = fingerprint
            .removePrefix("sha256:")
            .replace(":", "")
            .lowercase(Locale.ROOT)
        require(normalized.length == 64 && normalized.all { it in '0'..'9' || it in 'a'..'f' }) {
            "A SHA-256 certificate fingerprint must contain exactly 64 hexadecimal characters"
        }
        return ByteArray(32) { index ->
            normalized.substring(index * 2, index * 2 + 2).toInt(16).toByte()
        }
    }

    /**
     * Build a client socket factory that trusts only the pinned leaf certificate.
     * Certificate validity dates are still checked; hostname verification remains
     * the responsibility of HttpsURLConnection's unchanged default verifier.
     */
    internal fun pinnedTrustManager(fingerprint: String): X509TrustManager {
        val expected = parseSha256Fingerprint(fingerprint)
        return object : X509TrustManager {
            override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {
                throw CertificateException("Client certificates are not accepted by the Bridge client")
            }

            override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
                if (chain.isEmpty()) {
                    throw CertificateException("Bridge server did not present a certificate")
                }
                val leaf = chain[0]
                try {
                    leaf.checkValidity()
                } catch (error: Exception) {
                    throw CertificateException("Bridge server certificate is not currently valid", error)
                }
                val actual = try {
                    MessageDigest.getInstance("SHA-256").digest(leaf.encoded)
                } catch (error: Exception) {
                    throw CertificateException("Unable to fingerprint Bridge server certificate", error)
                }
                if (!MessageDigest.isEqual(expected, actual)) {
                    throw CertificateException("Bridge server certificate fingerprint does not match pairing")
                }
            }

            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
        }
    }

    fun socketFactory(fingerprint: String): SSLSocketFactory =
        SSLContext.getInstance("TLS").apply {
            init(null, arrayOf(pinnedTrustManager(fingerprint)), SecureRandom())
        }.socketFactory

    /** Apply pinning without weakening or replacing HTTPS hostname verification. */
    fun configure(connection: HttpsURLConnection, fingerprint: String) {
        connection.sslSocketFactory = socketFactory(fingerprint)
    }
}
