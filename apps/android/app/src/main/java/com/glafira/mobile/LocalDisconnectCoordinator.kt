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
    private val clearBridgeMetadata: () -> Unit,
    private val clearOwnerContext: () -> Unit,
    private val deleteDeviceIdentity: () -> Unit,
) {
    fun disconnect(): LocalDisconnectResult {
        val completed = mutableListOf<String>()
        val steps = listOf(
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
