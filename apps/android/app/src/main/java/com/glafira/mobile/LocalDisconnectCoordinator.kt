package com.glafira.mobile

internal sealed class LocalDisconnectResult {
    data class Completed(val completedSteps: List<String>) : LocalDisconnectResult()
    data class PartialFailure(
        val completedSteps: List<String>,
        val failedStep: String,
        val reason: String,
    ) : LocalDisconnectResult()
}

/** Runs local disconnect cleanup in order and stops at the first unconfirmed step. */
internal class LocalDisconnectCoordinator(
    private val clearSharedCache: () -> Unit,
    private val clearBridgeMetadata: () -> Unit,
    private val clearOwnerContext: () -> Unit,
    private val deleteDeviceIdentity: () -> Unit,
) {
    fun disconnect(): LocalDisconnectResult {
        val completed = mutableListOf<String>()
        val steps = listOf(
            "durable shared-data cache and sync cursors" to clearSharedCache,
            "Bridge pairing metadata and scheduled sync" to clearBridgeMetadata,
            "owner context and scheduled sync" to clearOwnerContext,
            "Android Keystore identity" to deleteDeviceIdentity,
        )
        for ((name, action) in steps) {
            try {
                action()
                completed += name
            } catch (error: Exception) {
                return LocalDisconnectResult.PartialFailure(
                    completedSteps = completed.toList(),
                    failedStep = name,
                    reason = error.message ?: error.javaClass.simpleName,
                )
            }
        }
        return LocalDisconnectResult.Completed(completed.toList())
    }
}

/** Invalidates UI callbacks that belong to a previous Bridge pairing or refresh generation. */
internal class SharedReadRequestGate {
    private var generation = 0L

    @Synchronized
    fun capture(): Long = generation

    @Synchronized
    fun invalidate() {
        generation += 1
    }

    @Synchronized
    fun isCurrent(candidate: Long): Boolean = candidate == generation
}
