package com.glafira.mobile.bridge

import okhttp3.CertificatePinner
import okhttp3.OkHttpClient
import java.util.Base64

/**
 * OkHttp SPKI pinning for the Android Bridge transport.
 *
 * OkHttp retains the platform TLS trust manager and hostname verifier. The
 * CertificatePinner is an additional check after normal chain validation;
 * it never replaces system CA validation or hostname verification.
 *
 * Pins are provisioned by the authenticated pairing/configuration flow.
 * Both the active and backup pins are mandatory so rotation can be staged.
 */
object BridgeTlsPinning {
    fun certificatePinner(hostname: String, currentPin: String, backupPin: String): CertificatePinner {
        require(isDnsHostname(hostname)) { "Bridge pin hostname must be a DNS hostname" }
        validateSpkiPin(currentPin)
        validateSpkiPin(backupPin)
        require(currentPin != backupPin) { "Current and backup SPKI pins must be distinct" }
        return CertificatePinner.Builder()
            .add(hostname, currentPin, backupPin)
            .build()
    }

    fun clientBuilder(hostname: String, currentPin: String, backupPin: String): OkHttpClient.Builder =
        OkHttpClient.Builder().certificatePinner(certificatePinner(hostname, currentPin, backupPin))

    private fun validateSpkiPin(pin: String) {
        require(pin.startsWith("sha256/")) { "SPKI pin must use sha256/ base64 format" }
        val decoded = try {
            Base64.getDecoder().decode(pin.removePrefix("sha256/"))
        } catch (error: IllegalArgumentException) {
            throw IllegalArgumentException("SPKI pin is not valid Base64", error)
        }
        require(decoded.size == 32) { "SPKI SHA-256 pin must decode to exactly 32 bytes" }
    }

    private fun isDnsHostname(hostname: String): Boolean =
        hostname.length in 1..253 &&
            hostname.split('.').all { label ->
                label.isNotEmpty() && label.length <= 63 &&
                    label.first().isLetterOrDigit() && label.last().isLetterOrDigit() &&
                    label.all { it.isLetterOrDigit() || it == '-' }
            }
}
