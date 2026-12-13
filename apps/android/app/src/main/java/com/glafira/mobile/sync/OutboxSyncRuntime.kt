package com.glafira.mobile.sync

import android.content.Context
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.BridgeSessionClient
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.BridgeConnectionProvider
import com.glafira.mobile.bridge.DeviceIdentityProvider
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.DeviceIdentityStore
import com.glafira.mobile.bridge.DeviceSession
import com.glafira.mobile.bridge.OwnerContextStore
import java.time.Instant

class DeviceWriteGrantDeniedException : SecurityException(
    "Owner has not granted operation delivery to this device",
)

interface OutboxSyncRuntime {
    fun runBatch(): OutboxSyncSummary
    fun validateReady()

    /** True when the current execution must stop until explicit owner recovery. */
    fun isPermanentFailure(): Boolean = false

    fun close()
}

fun interface OutboxSyncRuntimeFactory {
    fun create(context: Context, ownerScopeId: String, deviceId: String): OutboxSyncRuntime?
}

object OutboxSyncRuntimeRegistry {
    @Volatile
    var factory: OutboxSyncRuntimeFactory? = null
}

class AndroidOutboxSyncRuntime(
    context: Context,
    private val ownerScopeId: String,
    private val expectedDeviceId: String,
    private val sessionClientFactory: (DeviceIdentityProvider, BridgeConnectionProvider) -> BridgeReadTransport =
        { deviceIdentity, connectionProvider -> BridgeSessionClient(deviceIdentity, connectionProvider) },
) : OutboxSyncRuntime {
    private val appContext = context.applicationContext
    private val ownerContext = OwnerContextStore(appContext)
    private val connectionStore = BridgeConnectionStore(appContext)
    private val identity = DeviceIdentityStore(appContext)
    // The HTTP transport is bound to this exact pairing for its whole lifetime.
    private val transportConnection = connectionStore.load()
        ?: throw IllegalStateException("Bridge pairing is missing")
    private val sessionClient = sessionClientFactory(identity, connectionStore)
    private val sessionLock = Any()
    @Volatile private var session: DeviceSession? = null
    @Volatile private var rejected = false
    @Volatile private var permanentFailure = false

    private val tokenProvider = object : DeviceSessionTokenProvider {
        override fun accessToken(): String = synchronized(sessionLock) {
            check(!rejected) { "Bridge session was rejected; explicit owner refresh is required" }
            val connection = connectionStore.load()
                ?: throw IllegalStateException("Bridge pairing is missing")
            check(connection == transportConnection) { "Bridge pairing changed; background sync cancelled" }
            require(connection.deviceId == expectedDeviceId) { "Bridge pairing changed; background sync cancelled" }
            require(ownerContext.currentOwnerScopeId() == ownerScopeId) { "Authenticated owner context changed; background sync cancelled" }
            val current = session
            val active = if (current != null && current.expiresAt.isAfter(Instant.now().plusSeconds(30)) &&
                current.bridgeConnection == connection
            ) current else sessionClient.issueSession().also { issued ->
                check(issued.ownerScopeId == ownerScopeId) {
                    "Authenticated device session belongs to a different owner scope"
                }
                check(connectionStore.load() == connection && issued.bridgeConnection == transportConnection) {
                    "Bridge pairing changed during device-session issuance"
                }
                session = issued
            }
            if ("device:operations:write" !in active.scopes) {
                rejected = true
                session = null
                throw DeviceWriteGrantDeniedException()
            }
            active.accessToken
        }

        override fun invalidate() {
            synchronized(sessionLock) {
                session = null
                rejected = true
            }
        }
    }

    private val outbox = OutboxStore(appContext)
    private val worker = OutboxSyncWorker(
        store = outbox,
        transport = lazyTransport(),
        ownerId = ownerScopeId,
        shouldStop = { rejected },
    )

    private fun lazyTransport(): OperationTransport {
        val connection = transportConnection
        require(connection.deviceId == expectedDeviceId) { "Bridge pairing changed" }
        return BridgeOperationClient(
            endpoint = connection.bridgeUrl,
            certificateSha256 = connection.certificateSha256,
            accessTokenProvider = tokenProvider,
        )
    }

    override fun validateReady() {
        require(ownerContext.currentOwnerScopeId() == ownerScopeId) { "Authenticated owner context is missing or changed" }
        val connection = connectionStore.load() ?: throw IllegalStateException("Bridge pairing is missing")
        check(connection == transportConnection) { "Bridge pairing changed; background sync cancelled" }
        require(connection.deviceId == expectedDeviceId) { "Bridge pairing changed" }
        tokenProvider.accessToken()
    }

    override fun runBatch(): OutboxSyncSummary {
        try {
            validateReady()
        } catch (error: BridgeHttpException) {
            if (error.statusCode == 401 || error.statusCode == 403) {
                permanentFailure = true
                if (error.statusCode == 401) {
                    ownerContext.clearIfCurrent(ownerScopeId, transportConnection)
                } else {
                    OutboxSyncScheduler.markWriteGrantDeniedIfCurrent(
                        appContext, ownerScopeId, transportConnection
                    )
                }
                /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
                return OutboxSyncSummary(0, 0, 0, 0, 0)
            }
            val pending = outbox.pendingCount()
            if (pending > 0 && (error.statusCode == 0 || error.statusCode >= 500)) {
                return OutboxSyncSummary(pending, 0, 0, 0, pending)
            }
            throw error
        } catch (_: DeviceWriteGrantDeniedException) {
            permanentFailure = true
            OutboxSyncScheduler.markWriteGrantDeniedIfCurrent(
                appContext, ownerScopeId, transportConnection
            )
            /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
            return OutboxSyncSummary(0, 0, 0, 0, 0)
        } catch (_: SecurityException) {
            permanentFailure = true
            /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
            return OutboxSyncSummary(0, 0, 0, 0, 0)
        }
        val summary = worker.runBatch(OutboxStore.DEFAULT_BATCH_SIZE)
        if (rejected) {
            permanentFailure = true
            OutboxSyncScheduler.markWriteGrantDeniedIfCurrent(
                appContext, ownerScopeId, transportConnection
            )
            /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
            return summary.copy(deferred = 0)
        }
        return summary
    }

    override fun isPermanentFailure(): Boolean = permanentFailure

    override fun close() {
        outbox.close()
        session = null
    }
}
