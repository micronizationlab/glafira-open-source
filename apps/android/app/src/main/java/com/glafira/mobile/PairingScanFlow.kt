package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import java.time.Instant

internal sealed interface PairingScanOutcome {
    data object Cancelled : PairingScanOutcome
    data object NoPendingConfirmation : PairingScanOutcome
    data object ClaimSubmitted : PairingScanOutcome
    data class Invalid(val message: String) : PairingScanOutcome
    data class AwaitingOwnerConfirmation(
        val payload: PairingQrPayload,
    ) : PairingScanOutcome
}

/**
 * Keeps parsing and the owner-confirmation boundary independent from Android UI.
 * A parsed payload is one-use and is rechecked for expiry when the owner confirms.
 */
internal class PairingScanFlow(
    private val submitClaim: (PairingQrPayload) -> Unit,
    private val nowProvider: () -> Instant = { Instant.now() },
) {
    private var pendingPayload: PairingQrPayload? = null

    fun parse(contents: String?): PairingScanOutcome {
        pendingPayload = null
        if (contents.isNullOrBlank()) {
            return PairingScanOutcome.Cancelled
        }

        return try {
            val payload = PairingQrPayload.parse(contents, nowProvider())
            pendingPayload = payload
            PairingScanOutcome.AwaitingOwnerConfirmation(payload)
        } catch (error: IllegalArgumentException) {
            PairingScanOutcome.Invalid(
                error.message ?: "Pairing QR payload is invalid",
            )
        }
    }

    fun confirm(): PairingScanOutcome {
        val payload = pendingPayload ?: return PairingScanOutcome.NoPendingConfirmation
        pendingPayload = null
        if (!payload.expiresAt.isAfter(nowProvider())) {
            return PairingScanOutcome.Invalid("Pairing QR payload has expired")
        }

        submitClaim(payload)
        return PairingScanOutcome.ClaimSubmitted
    }

    fun cancel() {
        pendingPayload = null
    }
}
