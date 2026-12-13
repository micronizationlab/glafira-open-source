package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class PairingScanResultTest {
    private val now = Instant.parse("2026-12-10T12:00:00Z")
    private val validPayload = """
        {
          "protocol":"${PairingQrPayload.PROTOCOL}",
          "bridge_url":"https://192.168.1.20:9443",
          "certificate_sha256":"sha256:abababababababababababababababababababababababababababababababab",
          "pairing_code":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
          "challenge":"BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB",
          "expires_at":"2026-12-10T12:02:00Z"
        }
    """.trimIndent()

    @Test
    fun nullScanResultIsCancellation() {
        assertEquals(PairingScanResult.Cancelled, parsePairingScanResult(null, now))
    }

    @Test
    fun validScanProducesOnlyValidatedPreviewPayload() {
        val result = parsePairingScanResult(validPayload, now)
        assertTrue(result is PairingScanResult.Ready)
        assertEquals("https://192.168.1.20:9443", (result as PairingScanResult.Ready).payload.bridgeUrl)
    }

    @Test
    fun malformedAndExpiredPayloadsAreRejected() {
        assertTrue(parsePairingScanResult("{", now) is PairingScanResult.Invalid)
        val expired = validPayload.replace("2026-12-10T12:02:00Z", "2026-12-10T11:59:59Z")
        assertTrue(parsePairingScanResult(expired, now) is PairingScanResult.Invalid)
    }
}
