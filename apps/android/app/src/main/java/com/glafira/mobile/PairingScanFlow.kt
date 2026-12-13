package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import java.time.Instant

internal sealed class PairingScanOutcome {
    object Cancelled : PairingScanOutcome()
    data class Invalid(val message: String) : PairingScanOutcome()
    data class AwaitingOwnerConfirmation(val payload: PairingQrPayload) : PairingScanOutcome()
}

internal object PairingScanResultParser {
    fun parse(contents: String?, now: Instant = Instant.now()): PairingScanOutcome {
        if (contents.isNullOrBlank()) return PairingScanOutcome.Cancelled
        return try {
            PairingScanOutcome.AwaitingOwnerConfirmation(PairingQrPayload.parse(contents, now))
        } catch (error: IllegalArgumentException) {
            PairingScanOutcome.Invalid(error.message ?: "Invalid pairing QR code")
        }
    }
}

internal object PairingConfirmationFlow {
    fun request(
        payload: PairingQrPayload,
        showConfirmation: (PairingQrPayload, () -> Unit) -> Unit,
        submitClaim: (PairingQrPayload) -> Unit,
    ) {
        showConfirmation(payload) { submitClaim(payload) }
    }
}
