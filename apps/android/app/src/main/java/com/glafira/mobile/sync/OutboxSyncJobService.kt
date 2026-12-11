package com.glafira.mobile.sync

import android.app.job.JobParameters
import android.app.job.JobService
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeSessionClient
import com.glafira.mobile.bridge.DeviceIdentityException
import com.glafira.mobile.bridge.DeviceIdentityStore
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Executes one bounded durable outbox batch only while the saved device is
 * locally approved for the existing write scope. All credentials are in memory.
 */
class OutboxSyncJobService : JobService() {
    private val running = AtomicBoolean(false)
    private val stopRequested = AtomicBoolean(false)
    private val finishRequested = AtomicBoolean(false)

    @Volatile private var workerThread: Thread? = null
    @Volatile private var activeTransport: BridgeOperationClient? = null
    @Volatile private var activeStore: OutboxStore? = null
    @Volatile private var activeOwnerId: String? = null

    override fun onStartJob(params: JobParameters): Boolean {
        if (!running.compareAndSet(false, true)) return false
        stopRequested.set(false)
        finishRequested.set(false)

        val ownerId = LocalOwnerContextStore(this).loadOwnerId()
        val connectionStore = BridgeConnectionStore(this)
        val connection = try {
            connectionStore.load()
        } catch (_: Exception) {
            null
        }
        if (ownerId == null || connection == null ||
            !DeviceApprovalStore(this).isApprovedForOperations(connection.deviceId)
        ) {
            OutboxSyncScheduler.cancel(this)
            running.set(false)
            return false
        }

        val store = try {
            OutboxStore(this)
        } catch (_: Exception) {
            running.set(false)
            return false
        }
        if (store.pendingCount(ownerId) == 0) {
            store.close()
            OutboxSyncScheduler.cancel(this)
            running.set(false)
            return false
        }

        val sessionClient = BridgeSessionClient(DeviceIdentityStore(this), connectionStore)
        val tokenProvider = BridgeDeviceSessionTokenProvider(sessionClient, connectionStore)
        val transport = BridgeOperationClient(connectionStore, tokenProvider)
        activeTransport = transport
        activeStore = store
        activeOwnerId = ownerId

        workerThread = Thread({
            try {
                // A fresh server session and write scope are required before any operation POST.
                tokenProvider.session()
                val summary = OutboxSyncWorker(
                    store = store,
                    transport = transport,
                    ownerId = ownerId,
                ).runBatch(shouldStop = { stopRequested.get() })
                val hasRemaining = store.pendingCount(ownerId) > 0
                if (!stopRequested.get()) finish(params, reschedule = hasRemaining || summary.deferred > 0)
            } catch (error: OperationTransportException) {
                val pairingChanged = error.pairingChanged ||
                    (error.httpStatus == 409 && runCatching { connectionStore.load() != connection }.getOrDefault(true))
                if (error.httpStatus == 401 || error.httpStatus == 403 || pairingChanged) {
                    DeviceApprovalStore(this).clearForDevice(connection.deviceId)
                    OutboxSyncScheduler.cancel(this)
                    if (!stopRequested.get()) finish(params, reschedule = false)
                } else if (!stopRequested.get()) {
                    finish(params, reschedule = true)
                }
            } catch (error: BridgeHttpException) {
                val pairingChanged = error.statusCode == 409 &&
                    runCatching { connectionStore.load() != connection }.getOrDefault(true)
                if (error.statusCode == 401 || error.statusCode == 403 || pairingChanged) {
                    DeviceApprovalStore(this).clearForDevice(connection.deviceId)
                    OutboxSyncScheduler.cancel(this)
                    if (!stopRequested.get()) finish(params, reschedule = false)
                } else if (!stopRequested.get()) {
                    finish(params, reschedule = true)
                }
            } catch (_: DeviceIdentityException) {
                DeviceApprovalStore(this).clearForDevice(connection.deviceId)
                OutboxSyncScheduler.cancel(this)
                if (!stopRequested.get()) finish(params, reschedule = false)
            } catch (_: Exception) {
                if (!stopRequested.get()) finish(params, reschedule = true)
            } finally {
                store.close()
                activeTransport = null
                activeStore = null
                activeOwnerId = null
                workerThread = null
                running.set(false)
            }
        }, "glafira-outbox-sync").apply {
            isDaemon = true
            start()
        }
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        stopRequested.set(true)
        activeTransport?.cancel()
        workerThread?.interrupt()
        val ownerId = activeOwnerId
        val remaining = try {
            if (ownerId == null) false else (activeStore?.pendingCount(ownerId) ?: 0) > 0
        } catch (_: Exception) {
            true
        }
        return remaining
    }

    private fun finish(params: JobParameters, reschedule: Boolean) {
        if (finishRequested.compareAndSet(false, true)) {
            jobFinished(params, reschedule)
        }
    }
}
