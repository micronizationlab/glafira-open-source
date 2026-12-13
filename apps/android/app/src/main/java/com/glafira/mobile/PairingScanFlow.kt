package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import java.time.Instant

internal sealed interface PairingScanOutcome {
    data object Cancelled : PairingScanOutcome
    data class Invalid(val message: String) : PairingScanOutcome
    data class AwaitingOwnerConfirmation(val payload: PairingQrPayload) : PairingScanOutcome
}

/** Pure scan-result parsing; network pairing remains an explicit owner-confirmed action. */
internal class PairingScanFlow(
    private val submitClaim: (PairingQrPayload) -> Unit,
) {
    fun parse(contents: String?, now: Instant = Instant.now()): PairingScanOutcome {
        if (contents == null) return PairingScanOutcome.Cancelled
        return try {
            PairingScanOutcome.AwaitingOwnerConfirmation(PairingQrPayload.parse(contents, now))
        } catch (error: IllegalArgumentException) {
            PairingScanOutcome.Invalid(error.message ?: "Invalid pairing QR code")
        }
    }

    fun confirm(payload: PairingQrPayload) {
        submitClaim(payload)
    }
}
