package com.glafira.mobile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalDisconnectCoordinatorTest {
    @Test
    fun durableSharedCacheIsClearedBeforePairingAndDeviceIdentity() {
        val steps = mutableListOf<String>()
        val result = LocalDisconnectCoordinator(
            clearSharedCache = { steps += "cache" },
            clearBridgeMetadata = { steps += "pairing" },
            clearOwnerContext = { steps += "owner" },
            deleteDeviceIdentity = { steps += "identity" },
        ).disconnect()

        assertTrue(result is LocalDisconnectResult.Completed)
        assertEquals(listOf("cache", "pairing", "owner", "identity"), steps)
    }

    @Test
    fun disconnectStopsBeforeRemovingPairingWhenCacheErasureFails() {
        val steps = mutableListOf<String>()
        val result = LocalDisconnectCoordinator(
            clearSharedCache = { throw IllegalStateException("database unavailable") },
            clearBridgeMetadata = { steps += "pairing" },
            clearOwnerContext = { steps += "owner" },
            deleteDeviceIdentity = { steps += "identity" },
        ).disconnect()

        assertTrue(result is LocalDisconnectResult.PartialFailure)
        assertEquals("durable shared-data cache and sync cursors", (result as LocalDisconnectResult.PartialFailure).failedStep)
        assertTrue(steps.isEmpty())
    }
}
