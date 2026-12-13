package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class PairingScanFlowTest {
    private val now = Instant.parse("2026-12-13T12:00:00Z")

    private fun payload(expiresAt: String = "2026-12-13T12:02:00Z"): String = """
        {
          "protocol":"\${PairingQrPayload.PROTOCOL}",
          "bridge_url":"https://192.168.1.20:9443",
          "certificate_sha256":"sha256:\${"ab".repeat(32)}",
          "pairing_code":"\${"A".repeat(48)}",
          "challenge":"\${"B".repeat(48)}",
          "expires_at":"$expiresAt"
        }
    """.trimIndent()

    @Test
    fun validScanWaitsForExplicitOwnerConfirmationBeforeClaim() {
        val submitted = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(submitted::add)

        val outcome = flow.parse(payload(), now)

        assertTrue(outcome is PairingScanOutcome.AwaitingOwnerConfirmation)
        assertTrue(submitted.isEmpty())
        flow.confirm((outcome as PairingScanOutcome.AwaitingOwnerConfirmation).payload)
        assertEquals(1, submitted.size)
    }

    @Test
    fun cancelledScanDoesNotSubmitClaim() {
        val submitted = mutableListOf<PairingQrPayload>()
        val outcome = PairingScanFlow(submitted::add).parse(null, now)

        assertEquals(PairingScanOutcome.Cancelled, outcome)
        assertTrue(submitted.isEmpty())
    }

    @Test
    fun malformedAndExpiredScansAreRejectedWithoutClaim() {
        val submitted = mutableListOf<PairingQrPayload>()
        val flow = PairingScanFlow(submitted::add)

        assertTrue(flow.parse("{", now) is PairingScanOutcome.Invalid)
        assertTrue(
            flow.parse(payload(expiresAt = "2026-12-13T11:59:59Z"), now)
                is PairingScanOutcome.Invalid
        )
        assertTrue(submitted.isEmpty())
    }
}
