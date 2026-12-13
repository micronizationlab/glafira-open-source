package com.glafira.mobile

import com.glafira.mobile.bridge.PairingQrPayload
import java.time.Instant

/** Side-effect-free result mapping for the ZXing Activity Result callback. */
sealed interface PairingScanResult {
    data object Cancelled : PairingScanResult
    data class Invalid(val message: String) : PairingScanResult
    data class Ready(val payload: PairingQrPayload) : PairingScanResult
}

internal fun parsePairingScanResult(
    contents: String?,
    now: Instant = Instant.now(),
): PairingScanResult {
    if (contents == null) return PairingScanResult.Cancelled
    return try {
        PairingScanResult.Ready(PairingQrPayload.parse(contents, now))
    } catch (error: IllegalArgumentException) {
        PairingScanResult.Invalid(error.message ?: "Invalid pairing QR code")
    }
}
