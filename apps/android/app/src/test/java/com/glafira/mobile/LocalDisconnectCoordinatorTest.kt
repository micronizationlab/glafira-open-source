package com.glafira.mobile

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalDisconnectCoordinatorTest {
    @Test
    fun completesBridgeOwnerAndIdentityCleanupInOrder() {
        val calls = mutableListOf<String>()
        val result = LocalDisconnectCoordinator(
            clearBridgeMetadata = { calls += "bridge" },
            clearOwnerContext = { calls += "owner" },
            deleteDeviceIdentity = { calls += "identity" },
        ).disconnect()

        assertEquals(listOf("bridge", "owner", "identity"), calls)
        assertEquals(
            LocalDisconnectResult.Completed(
                listOf(
                    "Bridge pairing metadata and scheduled sync",
                    "owner context and scheduled sync",
                    "Android Keystore identity",
                )
            ),
            result,
        )
    }

    @Test
    fun bridgeFailureStopsBeforeAnyIdentityOrOwnerMetadataIsRemoved() {
        val calls = mutableListOf<String>()
        val result = LocalDisconnectCoordinator(
            clearBridgeMetadata = { calls += "bridge"; error("scheduler unavailable") },
            clearOwnerContext = { calls += "owner" },
            deleteDeviceIdentity = { calls += "identity" },
        ).disconnect()

        assertEquals(listOf("bridge"), calls)
        assertEquals(
            LocalDisconnectResult.PartialFailure(
                emptyList(),
                "Bridge pairing metadata and scheduled sync",
                "scheduler unavailable",
            ),
            result,
        )
    }

    @Test
    fun ownerContextFailurePreservesDeviceIdentityForRetry() {
        val calls = mutableListOf<String>()
        val result = LocalDisconnectCoordinator(
            clearBridgeMetadata = { calls += "bridge" },
            clearOwnerContext = { calls += "owner"; error("owner store unavailable") },
            deleteDeviceIdentity = { calls += "identity" },
        ).disconnect()

        assertEquals(listOf("bridge", "owner"), calls)
        assertEquals(
            LocalDisconnectResult.PartialFailure(
                listOf("Bridge pairing metadata and scheduled sync"),
                "owner context and scheduled sync",
                "owner store unavailable",
            ),
            result,
        )
    }

    @Test
    fun identityFailureReportsPartialResetAfterPairingAndOwnerContextWereCleared() {
        val calls = mutableListOf<String>()
        val result = LocalDisconnectCoordinator(
            clearBridgeMetadata = { calls += "bridge" },
            clearOwnerContext = { calls += "owner" },
            deleteDeviceIdentity = { calls += "identity"; error("Keystore unavailable") },
        ).disconnect()

        assertEquals(listOf("bridge", "owner", "identity"), calls)
        assertEquals(
            LocalDisconnectResult.PartialFailure(
                listOf(
                    "Bridge pairing metadata and scheduled sync",
                    "owner context and scheduled sync",
                ),
                "Android Keystore identity",
                "Keystore unavailable",
            ),
            result,
        )
    }
}

class SharedReadRequestGateTest {
    @Test
    fun disconnectInvalidatesCallbacksCapturedBeforeTheReset() {
        val gate = SharedReadRequestGate()
        val inFlightRequest = gate.capture()
        assertTrue(gate.isCurrent(inFlightRequest))

        gate.invalidate()

        assertFalse(gate.isCurrent(inFlightRequest))
        val postDisconnectRequest = gate.capture()
        assertTrue(gate.isCurrent(postDisconnectRequest))
    }
}
