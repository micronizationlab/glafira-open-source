package com.glafira.mobile.bridge

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class PairingScanResultTest {
    private val now = Instant.parse("2026-12-14T12:00:00Z")

    private fun payload(expiresAt: String = "2026-12-14T12:02:00Z"): String =
        """
        {
          "protocol":"${PairingQrPayload.PROTOCOL}",
          "bridge_url":"https://192.168.1.20:9443",
          "certificate_sha256":"sha256:${"ab".repeat(32)}",
          "pairing_code":"${"A".repeat(48)}",
          "challenge":"${"B".repeat(48)}",
          "expires_at":"$expiresAt"
        }
        """.trimIndent()

    @Test
    fun nullAndBlankResultsAreCancellation() {
        assertEquals(PairingScanResult.Cancelled, classifyPairingScanResult(null, now))
        assertEquals(PairingScanResult.Cancelled, classifyPairingScanResult("  ", now))
    }

    @Test
    fun malformedAndExpiredResultsAreRejectedWithoutClaiming() {
        val malformed = classifyPairingScanResult("{", now)
        assertTrue(malformed is PairingScanResult.Invalid)

        val expired = classifyPairingScanResult(payload("2026-12-14T11:59:59Z"), now)
        assertTrue(expired is PairingScanResult.Invalid)
    }

    @Test
    fun validPayloadIsOnlyMarkedForOwnerConfirmation() {
        val result = classifyPairingScanResult(payload(), now)

        assertTrue(result is PairingScanResult.AwaitingOwnerConfirmation)
        val pending = result as PairingScanResult.AwaitingOwnerConfirmation
        assertEquals("https://192.168.1.20:9443", pending.payload.bridgeUrl)
        assertEquals("A".repeat(48), pending.payload.pairingCode)
    }
}
