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

interface OutboxSyncRuntime {
    fun runBatch(): OutboxSyncSummary
    fun validateReady()

    /** True when the current execution must stop until explicit owner recovery. */
    fun isPermanentFailure(): Boolean = false

    fun close()
}

fun interface OutboxSyncRuntimeFactory {
    fun create(context: Context, ownerId: String, deviceId: String): OutboxSyncRuntime?
}

object OutboxSyncRuntimeRegistry {
    @Volatile
    var factory: OutboxSyncRuntimeFactory? = null
}

class AndroidOutboxSyncRuntime(
    context: Context,
    private val ownerId: String,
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

    private fun activeSession(): DeviceSession = synchronized(sessionLock) {
        check(!rejected) { "Bridge session was rejected; explicit owner refresh is required" }
        val connection = connectionStore.load()
            ?: throw IllegalStateException("Bridge pairing is missing")
        check(connection == transportConnection) { "Bridge pairing changed; background sync cancelled" }
        require(connection.deviceId == expectedDeviceId) { "Bridge pairing changed; background sync cancelled" }
        require(ownerContext.currentOwnerId() == ownerId) { "Authenticated owner context changed; background sync cancelled" }
        val current = session
        val active = if (current != null && current.expiresAt.isAfter(Instant.now().plusSeconds(30)) &&
            current.bridgeConnection == connection
        ) current else sessionClient.issueSession().also { issued ->
            check(connectionStore.load() == connection && issued.bridgeConnection == transportConnection) {
                "Bridge pairing changed during device-session issuance"
            }
            session = issued
        }
        active
    }

    private fun sessionFor(requiredScope: String): DeviceSession =
        activeSession().also { active ->
            if (requiredScope !in active.scopes) {
                throw SecurityException("Owner has not granted the required device scope")
            }
        }

    private fun invalidateSession() {
        synchronized(sessionLock) {
            session = null
            rejected = true
        }
    }

    private val tokenProvider = object : DeviceSessionTokenProvider {
        override fun accessToken(): String = sessionFor("device:operations:write").accessToken
        override fun invalidate() = invalidateSession()
    }

    private val readTokenProvider = object : DeviceSessionTokenProvider {
        override fun accessToken(): String = sessionFor("device:projects:read").accessToken
        override fun invalidate() = invalidateSession()
    }

    private fun hasScope(scope: String): Boolean = synchronized(sessionLock) {
        !rejected && session?.scopes?.contains(scope) == true
    }

    private fun hasOperationWriteScope(): Boolean = hasScope("device:operations:write")
    private fun hasSharedReadScope(): Boolean = hasScope("device:projects:read")

    private val outbox = OutboxStore(appContext)
    private val worker = OutboxSyncWorker(
        store = outbox,
        transport = lazyTransport(),
        ownerId = ownerId,
        shouldStop = { rejected },
    )

    private val sharedDataSyncWorker = SharedDataSyncWorker(
        store = outbox,
        transport = BridgeChangeFeedClient(
            endpoint = transportConnection.bridgeUrl,
            certificateSha256 = transportConnection.certificateSha256,
            accessTokenProvider = readTokenProvider,
        ),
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
        require(ownerContext.currentOwnerId() == ownerId) { "Authenticated owner context is missing or changed" }
        val connection = connectionStore.load() ?: throw IllegalStateException("Bridge pairing is missing")
        check(connection == transportConnection) { "Bridge pairing changed; background sync cancelled" }
        require(connection.deviceId == expectedDeviceId) { "Bridge pairing changed" }
        activeSession()
        if (!hasSharedReadScope() && !hasOperationWriteScope()) {
            throw SecurityException("Owner has not granted a shared-read or operation-write device scope")
        }
    }

    override fun runBatch(): OutboxSyncSummary {
        try {
            validateReady()
        } catch (error: BridgeHttpException) {
            if (error.statusCode == 401 || error.statusCode == 403) {
                permanentFailure = true
                /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
                return OutboxSyncSummary(0, 0, 0, 0, 0)
            }
            val pending = outbox.pendingCount()
            if (pending > 0 && (error.statusCode == 0 || error.statusCode >= 500)) {
                return OutboxSyncSummary(pending, 0, 0, 0, pending)
            }
            throw error
        } catch (error: SecurityException) {
            permanentFailure = true
            /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
            return OutboxSyncSummary(0, 0, 0, 0, 0)
        }
        val inbound = if (hasSharedReadScope()) {
            try {
                sharedDataSyncWorker.runBatch()
            } catch (error: ChangeFeedTransportException) {
                if (error.httpStatus == 401 || error.httpStatus == 403 || error.httpStatus == 413) {
                    permanentFailure = true
                    /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
                    return OutboxSyncSummary(0, 0, 0, 0, 0)
                }
                SharedDataSyncSummary(appliedChanges = 0, deferred = 1)
            }
        } else {
            SharedDataSyncSummary(appliedChanges = 0, deferred = 0)
        }
        if (rejected) {
            permanentFailure = true
            return OutboxSyncSummary(0, 0, 0, 0, 0)
        }
        val summary = if (hasOperationWriteScope()) {
            worker.runBatch(OutboxStore.DEFAULT_BATCH_SIZE)
        } else {
            OutboxSyncSummary(0, 0, 0, 0, 0)
        }
        if (rejected) {
            permanentFailure = true
            /* JobService owns completion; a stale runtime must not cancel the shared job ID. */
            return summary.copy(deferred = 0)
        }
        return summary.copy(deferred = summary.deferred + inbound.deferred)
    }

    override fun isPermanentFailure(): Boolean = permanentFailure

    override fun close() {
        outbox.close()
        session = null
    }
}
