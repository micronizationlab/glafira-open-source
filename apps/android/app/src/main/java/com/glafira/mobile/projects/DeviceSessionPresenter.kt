package com.glafira.mobile.projects

/**
 * Converts transport/session outcomes into owner-facing recovery guidance.
 * It deliberately does not infer a write grant from a successful read session.
 */
enum class DeviceSessionAction {
    NONE,
    SCAN_PAIRING_QR,
    REFRESH,
    REENROLL,
}

data class DeviceSessionPresentation(
    val title: String,
    val detail: String,
    val action: DeviceSessionAction,
    val actionLabel: String,
)

object DeviceSessionPresenter {
    fun present(
        snapshot: SharedReadSnapshot,
        paired: Boolean,
        writeGrantDenied: Boolean,
    ): DeviceSessionPresentation {
        if (!paired || snapshot.freshness == SharedReadFreshness.NOT_PAIRED) {
            return DeviceSessionPresentation(
                "Not paired",
                "Connect this device by scanning a new QR code from Windows Mother.",
                DeviceSessionAction.SCAN_PAIRING_QR,
                "Scan pairing QR",
            )
        }

        return when (snapshot.freshness) {
            SharedReadFreshness.CURRENT -> if (writeGrantDenied) {
                DeviceSessionPresentation(
                    "Trusted device · read access active · write access denied",
                    "Shared data is current. Background operations remain paused until the owner grants write access in Windows Mother.",
                    DeviceSessionAction.REFRESH,
                    "Recheck write permission",
                )
            } else {
                DeviceSessionPresentation(
                    "Trusted device · session active",
                    "Shared project and task read access is active. Background write permission is checked separately.",
                    DeviceSessionAction.NONE,
                    "",
                )
            }
            SharedReadFreshness.ACCESS_DENIED -> DeviceSessionPresentation(
                "Read access not granted",
                "The owner has not granted project and task read access. Ask the owner to approve it in Windows Mother, then refresh.",
                DeviceSessionAction.REFRESH,
                "Refresh permissions",
            )
            SharedReadFreshness.SESSION_EXPIRED -> {
                val message = snapshot.message.lowercase()
                if ("identity needs owner-authorized re-enrollment" in message) {
                    DeviceSessionPresentation(
                        "Device identity requires re-enrollment",
                        "The local device identity cannot be used. Disconnect this local pairing, then scan a new QR code from Windows Mother. Remote trust is not revoked by local disconnect.",
                        DeviceSessionAction.REENROLL,
                        "Disconnect and re-enroll",
                    )
                } else if ("owner re-approval is required" in message) {
                    DeviceSessionPresentation(
                        "Pending owner approval",
                        "This device is not currently trusted. Approve or re-approve it in Windows Mother, then refresh this screen.",
                        DeviceSessionAction.REFRESH,
                        "Refresh after owner approval",
                    )
                } else {
                    DeviceSessionPresentation(
                        "Device session expired",
                        "Refresh to request a new proof-bound session. A transient network failure is not treated as revocation.",
                        DeviceSessionAction.REFRESH,
                        "Renew session",
                    )
                }
            }
            SharedReadFreshness.OFFLINE -> if ("pairing changed" in snapshot.message.lowercase()) {
                DeviceSessionPresentation(
                    "Bridge pairing changed",
                    "The previous shared-data cache was cleared. Refresh to establish a session for the current pairing.",
                    DeviceSessionAction.REFRESH,
                    "Refresh new pairing",
                )
            } else {
                DeviceSessionPresentation(
                    "Core Lite unavailable",
                    "The connection could not be verified. Existing cached data, if shown, is not current. Check the network and retry.",
                    DeviceSessionAction.REFRESH,
                    "Retry connection",
                )
            }
            SharedReadFreshness.STALE -> DeviceSessionPresentation(
                "Connection unavailable · showing stale data",
                "The saved data is not current. Check the network and retry; transient failures do not revoke device trust.",
                DeviceSessionAction.REFRESH,
                "Retry connection",
            )
            SharedReadFreshness.ERROR -> DeviceSessionPresentation(
                "Unable to verify device session",
                "Check the saved pairing and connection. If the pairing metadata is invalid, scan a new QR code.",
                DeviceSessionAction.REFRESH,
                "Retry connection",
            )
            SharedReadFreshness.NOT_PAIRED -> error("Handled before state mapping")
        }
    }
}
