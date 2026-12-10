package com.glafira.mobile.bridge

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.Instant

class PairingQrPayloadTest {
    private val now = Instant.parse("2026-12-10T12:00:00Z")

    private fun payload(
        bridgeUrl: String = "https://192.168.1.20:9443",
        certificateSha256: String = "sha256:" + "ab".repeat(32),
        pairingCode: String = "A".repeat(48),
        challenge: String = "B".repeat(48),
        expiresAt: String = "2026-12-10T12:02:00Z",
        protocol: String = PairingQrPayload.PROTOCOL,
        extra: String = "",
    ): String = """
        {
          "protocol":"$protocol",
          "bridge_url":"$bridgeUrl",
          "certificate_sha256":"$certificateSha256",
          "pairing_code":"$pairingCode",
          "challenge":"$challenge",
          "expires_at":"$expiresAt"$extra
        }
    """.trimIndent()

    @Test
    fun parsesDesktopPayloadWithoutChangingValues() {
        val parsed = PairingQrPayload.parse(payload(), now)

        assertEquals("https://192.168.1.20:9443", parsed.bridgeUrl)
        assertEquals("sha256:" + "ab".repeat(32), parsed.certificateSha256)
        assertEquals("A".repeat(48), parsed.pairingCode)
        assertEquals("B".repeat(48), parsed.challenge)
        assertEquals(Instant.parse("2026-12-10T12:02:00Z"), parsed.expiresAt)
    }

    @Test
    fun acceptsDnsHostAndIpv6LanEndpoint() {
        assertEquals(
            "https://mother.local:9443",
            PairingQrPayload.parse(payload(bridgeUrl = "https://mother.local:9443"), now).bridgeUrl,
        )
        assertEquals(
            "https://[fd00::20]:9443",
            PairingQrPayload.parse(payload(bridgeUrl = "https://[fd00::20]:9443"), now).bridgeUrl,
        )
    }

    @Test
    fun rejectsMalformedJsonAndUnsupportedProtocol() {
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse("{", now)
        }
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(protocol = "glafira.device-pairing.v2"), now)
        }
    }

    @Test
    fun rejectsMissingAndUnexpectedFields() {
        val missing = payload().replace("\"challenge\":\"BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB\",", "")
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(missing, now)
        }
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(extra = ",\n          \"session_token\":\"secret\""), now)
        }
    }

    @Test
    fun rejectsLoopbackUnspecifiedMulticastAndNonCanonicalIpv6Endpoints() {
        val unsafe = listOf(
            "https://[::1]:9443",
            "https://[::]:9443",
            "https://[ff02::1]:9443",
            "https://[fe80::1%25eth0]:9443",
            "https://mother.local:65536",
            "https://mother.local:0",
        )
        unsafe.forEach { endpoint ->
            assertThrows(endpoint, IllegalArgumentException::class.java) {
                PairingQrPayload.parse(payload(bridgeUrl = endpoint), now)
            }
        }
    }

    @Test
    fun rejectsExpiredOrMalformedExpiry() {
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(expiresAt = "2026-12-10T11:59:59Z"), now)
        }
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(expiresAt = "not-a-date"), now)
        }
    }

    @Test
    fun rejectsInvalidTokensAndCertificatePins() {
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(pairingCode = "short"), now)
        }
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(challenge = "contains spaces " + "x".repeat(40)), now)
        }
        assertThrows(IllegalArgumentException::class.java) {
            PairingQrPayload.parse(payload(certificateSha256 = "sha256:" + "gg".repeat(32)), now)
        }
    }

    @Test
    fun rejectsInsecureOrAmbiguousBridgeUrls() {
        val unsafe = listOf(
            "http://192.168.1.20:9443",
            "https://192.168.1.20",
            "https://localhost:9443",
            "https://127.0.0.1:9443",
            "https://127.1:9443",
            "https://2130706433:9443",
            "https://0177.0.0.1:9443",
            "https://0.0.0.0:9443",
            "https://224.0.0.1:9443",
            "https://user@192.168.1.20:9443",
            "https://192.168.1.20:9443/path",
            "https://192.168.1.20:9443/?token=x",
            "https://192.168.1.20:9443/#fragment",
        )
        unsafe.forEach { endpoint ->
            assertThrows(endpoint, IllegalArgumentException::class.java) {
                PairingQrPayload.parse(payload(bridgeUrl = endpoint), now)
            }
        }
    }
}
