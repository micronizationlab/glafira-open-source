package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class PairingScanFlowTest {
    private val scanTime = Instant.parse("2026-12-10T12:00:00Z")

    private fun payload(
        expiresAt: String = "2026-12-10T12:02:00Z",
    ): String = """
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
    fun validScanDoesNotSubmitClaimUntilOwnerConfirms() {
        val claimed = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(claimed::add) { scanTime }

        val outcome = flow.parse(payload())
        assertTrue(outcome is PairingScanOutcome.AwaitingOwnerConfirmation)
        assertTrue(claimed.isEmpty())

        assertEquals(PairingScanOutcome.ClaimSubmitted, flow.confirm())
        assertEquals(1, claimed.size)
        assertEquals(PairingQrPayload.parse(payload(), scanTime), claimed.single())
        assertEquals(PairingScanOutcome.NoPendingConfirmation, flow.confirm())
        assertEquals(1, claimed.size)
    }

    @Test
    fun cancelledScanClearsPendingPayloadWithoutClaiming() {
        val claimed = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(claimed::add) { scanTime }
        assertTrue(flow.parse(payload()) is PairingScanOutcome.AwaitingOwnerConfirmation)

        assertEquals(PairingScanOutcome.Cancelled, flow.parse(null))
        assertEquals(PairingScanOutcome.Cancelled, flow.parse("   "))
        assertEquals(PairingScanOutcome.NoPendingConfirmation, flow.confirm())
        assertTrue(claimed.isEmpty())
    }

    @Test
    fun malformedPayloadIsRejectedWithoutClaiming() {
        val claimed = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(claimed::add) { scanTime }

        assertTrue(flow.parse("{") is PairingScanOutcome.Invalid)
        assertTrue(claimed.isEmpty())
        assertEquals(PairingScanOutcome.NoPendingConfirmation, flow.confirm())
    }

    @Test
    fun expiredPayloadIsRejectedBeforeConfirmation() {
        val claimed = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(claimed::add) { scanTime }

        assertTrue(
            flow.parse(payload(expiresAt = "2026-12-10T11:59:59Z"))
                is PairingScanOutcome.Invalid,
        )
        assertTrue(claimed.isEmpty())
    }

    @Test
    fun expiryIsRecheckedWhenOwnerConfirms() {
        var now = scanTime
        val claimed = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(claimed::add) { now }

        assertTrue(flow.parse(payload()) is PairingScanOutcome.AwaitingOwnerConfirmation)
        now = Instant.parse("2026-12-10T12:02:00Z")

        val outcome = flow.confirm()
        assertTrue(outcome is PairingScanOutcome.Invalid)
        assertEquals("Pairing QR payload has expired", (outcome as PairingScanOutcome.Invalid).message)
        assertTrue(claimed.isEmpty())
    }

    @Test
    fun explicitCancellationClearsPendingConfirmation() {
        val claimed = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(claimed::add) { scanTime }
        assertTrue(flow.parse(payload()) is PairingScanOutcome.AwaitingOwnerConfirmation)

        flow.cancel()

        assertEquals(PairingScanOutcome.NoPendingConfirmation, flow.confirm())
        assertTrue(claimed.isEmpty())
    }
}
