package com.glafira.mobile.projects

import org.junit.Assert.assertEquals
import org.junit.Test

class DeviceSessionPresenterTest {
    @Test
    fun unpairedDeviceOffersPairingQr() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(freshness = SharedReadFreshness.NOT_PAIRED),
            paired = false,
            writeGrantDenied = false,
        )
        assertEquals("Not paired", result.title)
        assertEquals(DeviceSessionAction.SCAN_PAIRING_QR, result.action)
    }

    @Test
    fun readPermissionDenialIsNotPresentedAsExpiredOrRevokedTrust() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(freshness = SharedReadFreshness.ACCESS_DENIED),
            paired = true,
            writeGrantDenied = false,
        )
        assertEquals("Read access not granted", result.title)
        assertEquals(DeviceSessionAction.REFRESH, result.action)
    }

    @Test
    fun ownerReapprovalIsDistinctFromExpiredSession() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(
                freshness = SharedReadFreshness.SESSION_EXPIRED,
                message = "Device is no longer trusted; owner re-approval is required",
            ),
            paired = true,
            writeGrantDenied = false,
        )
        assertEquals("Pending owner approval", result.title)
        assertEquals("Refresh after owner approval", result.actionLabel)
    }

    @Test
    fun unusableDeviceIdentityOffersExplicitLocalReenrollment() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(
                freshness = SharedReadFreshness.SESSION_EXPIRED,
                message = "Device identity needs owner-authorized re-enrollment",
            ),
            paired = true,
            writeGrantDenied = false,
        )
        assertEquals(DeviceSessionAction.REENROLL, result.action)
        assertEquals("Disconnect and re-enroll", result.actionLabel)
    }

    @Test
    fun pairingChangeHasItsOwnRecoveryAction() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(
                freshness = SharedReadFreshness.OFFLINE,
                message = "Bridge pairing changed; previous shared cache was cleared",
            ),
            paired = true,
            writeGrantDenied = false,
        )
        assertEquals("Bridge pairing changed", result.title)
        assertEquals("Refresh new pairing", result.actionLabel)
    }

    @Test
    fun transientOfflineStateDoesNotClaimDeviceRevocation() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(freshness = SharedReadFreshness.OFFLINE),
            paired = true,
            writeGrantDenied = false,
        )
        assertEquals("Core Lite unavailable", result.title)
        assertEquals(DeviceSessionAction.REFRESH, result.action)
    }

    @Test
    fun successfulReadDoesNotImplyWritePermission() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(freshness = SharedReadFreshness.CURRENT),
            paired = true,
            writeGrantDenied = true,
        )
        assertEquals("Trusted device · read access active · write access denied", result.title)
        assertEquals(DeviceSessionAction.REFRESH, result.action)
    }

    @Test
    fun activeReadSessionDoesNotClaimBackgroundWriteGrant() {
        val result = DeviceSessionPresenter.present(
            SharedReadSnapshot(freshness = SharedReadFreshness.CURRENT),
            paired = true,
            writeGrantDenied = false,
        )
        assertEquals("Trusted device · session active", result.title)
        assertEquals(DeviceSessionAction.NONE, result.action)
    }
}
