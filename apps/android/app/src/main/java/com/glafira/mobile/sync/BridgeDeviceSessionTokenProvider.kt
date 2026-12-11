package com.glafira.mobile.sync

import com.glafira.mobile.bridge.BridgeConnection
import com.glafira.mobile.bridge.BridgeConnectionProvider
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.DeviceSession
import java.time.Instant

/**
 * In-memory session adapter for operation delivery. It never persists bearer
 * tokens and refuses a token whose issuing Bridge no longer matches pairing.
 */
class BridgeDeviceSessionTokenProvider(
    private val sessionClient: BridgeReadTransport,
    private val connectionProvider: BridgeConnectionProvider,
    private val now: () -> Instant = { Instant.now() },
) : DeviceSessionTokenProvider {
    @Volatile
    private var cachedSession: DeviceSession? = null

    @Synchronized
    override fun session(): DeviceSession {
        val currentConnection = connectionProvider.load()
            ?: throw OperationTransportException(
                "Android is not paired with an approved GLAFIRA Bridge",
                httpStatus = 409,
                pairingChanged = true,
            )
        cachedSession?.let { cached ->
            if (cached.bridgeConnection == currentConnection &&
                cached.expiresAt.isAfter(now().plusSeconds(30))
            ) {
                requireWriteScope(cached)
                return cached
            }
        }

        val issued = try {
            sessionClient.issueSession()
        } catch (error: BridgeHttpException) {
            throw OperationTransportException(
                "Core Lite device-session request failed (HTTP ${error.statusCode})",
                httpStatus = error.statusCode,
                retryable = error.statusCode == 0 || error.statusCode >= 500,
                pairingChanged = error.statusCode == 409,
                cause = error,
            )
        }
        if (issued.bridgeConnection != currentConnection ||
            connectionProvider.load() != currentConnection
        ) {
            throw OperationTransportException(
                "Bridge pairing changed while issuing the device session",
                httpStatus = 409,
            )
        }
        requireWriteScope(issued)
        cachedSession = issued
        return issued
    }

    @Synchronized
    override fun invalidate() {
        cachedSession = null
    }

    private fun requireWriteScope(session: DeviceSession) {
        if (DeviceApprovalStore.OPERATIONS_WRITE_SCOPE !in session.scopes) {
            cachedSession = null
            throw OperationTransportException(
                "Owner approval for device:operations:write is required",
                httpStatus = 403,
            )
        }
        if (session.bridgeConnection == null) {
            cachedSession = null
            throw OperationTransportException(
                "Device session is not bound to its issuing Bridge",
                httpStatus = 401,
            )
        }
    }
}
