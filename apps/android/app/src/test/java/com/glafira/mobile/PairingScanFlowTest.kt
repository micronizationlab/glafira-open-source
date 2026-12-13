package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class PairingScanFlowTest {
    private val now = Instant.parse("2026-12-13T12:00:00Z")

    private fun payload(expiresAt: String = "2026-12-13T12:02:00Z"): String = """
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
    fun validScanProducesPayloadAwaitingOwnerConfirmation() {
        val outcome = PairingScanResultParser.parse(payload(), now)

        assertTrue(outcome is PairingScanOutcome.AwaitingOwnerConfirmation)
        assertEquals(
            "https://192.168.1.20:9443",
            (outcome as PairingScanOutcome.AwaitingOwnerConfirmation).payload.bridgeUrl,
        )
    }

    @Test
    fun cancelledScanDoesNotProducePairingPayload() {
        assertEquals(PairingScanOutcome.Cancelled, PairingScanResultParser.parse(null, now))
        assertEquals(PairingScanOutcome.Cancelled, PairingScanResultParser.parse("", now))
    }

    @Test
    fun malformedScanIsRejectedBeforeConfirmation() {
        val outcome = PairingScanResultParser.parse("{", now)

        assertTrue(outcome is PairingScanOutcome.Invalid)
    }

    @Test
    fun expiredScanIsRejectedBeforeConfirmation() {
        val outcome = PairingScanResultParser.parse(payload("2026-12-13T11:59:59Z"), now)

        assertTrue(outcome is PairingScanOutcome.Invalid)
    }

    @Test
    fun pairingClaimIsNotSubmittedUntilOwnerConfirms() {
        val payload = PairingQrPayload.parse(payload(), now)
        var confirmationAction: (() -> Unit)? = null
        var claimedPayload: PairingQrPayload? = null

        PairingConfirmationFlow.request(
            payload = payload,
            showConfirmation = { _, confirm -> confirmationAction = confirm },
            submitClaim = { claimedPayload = it },
        )

        assertFalse(claimedPayload != null)
        assertNotNull(confirmationAction)
        confirmationAction!!.invoke()
        assertEquals(payload, claimedPayload)
    }
}
