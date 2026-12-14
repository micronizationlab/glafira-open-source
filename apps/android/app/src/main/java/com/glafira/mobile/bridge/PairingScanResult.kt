package com.glafira.mobile.bridge

import java.time.Instant

/**
 * Side-effect-free classification of the result returned by ZXing.
 *
 * A valid QR payload is deliberately represented as awaiting owner confirmation;
 * parsing alone never starts a Bridge claim or network request.
 */
sealed interface PairingScanResult {
    data object Cancelled : PairingScanResult
    data class Invalid(val message: String) : PairingScanResult
    data class AwaitingOwnerConfirmation(val payload: PairingQrPayload) : PairingScanResult
}

internal fun classifyPairingScanResult(
    contents: String?,
    now: Instant = Instant.now(),
): PairingScanResult {
    if (contents.isNullOrBlank()) return PairingScanResult.Cancelled
    return try {
        PairingScanResult.AwaitingOwnerConfirmation(PairingQrPayload.parse(contents, now))
    } catch (error: IllegalArgumentException) {
        PairingScanResult.Invalid(error.message ?: "Invalid pairing QR code")
    }
}
