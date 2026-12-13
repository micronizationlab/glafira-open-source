package com.glafira.mobile.sync

import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.ComponentName
import android.content.Context
import android.os.PersistableBundle
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.OwnerContextStore

internal interface OutboxJobScheduler {
    val allPendingJobs: List<JobInfo>
    fun schedule(job: JobInfo): Int
    fun cancel(jobId: Int)
}

private class AndroidOutboxJobScheduler(
    private val delegate: JobScheduler,
) : OutboxJobScheduler {
    override val allPendingJobs: List<JobInfo>
        get() = delegate.allPendingJobs

    override fun schedule(job: JobInfo): Int = delegate.schedule(job)

    override fun cancel(jobId: Int) = delegate.cancel(jobId)
}

object OutboxSyncScheduler {
    @Volatile
    internal var jobSchedulerFactory: (Context) -> OutboxJobScheduler = { app ->
        AndroidOutboxJobScheduler(
            app.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler
        )
    }

    const val JOB_ID = 0x474C41
    const val OWNER_SCOPE_ID_EXTRA = "glafira.sync.owner_scope_id"
    @Deprecated("Use OWNER_SCOPE_ID_EXTRA")
    const val OWNER_ID_EXTRA = OWNER_SCOPE_ID_EXTRA
    const val DEVICE_ID_EXTRA = "glafira.sync.device_id"
    private const val BACKOFF_MILLIS = 30_000L
    private const val PREFERENCES = "glafira_sync_scheduler"
    private const val WRITE_DENIED_OWNER_SCOPE = "write_denied_owner_scope_id"
    private const val WRITE_DENIED_DEVICE_ID = "write_denied_device_id"

    /**
     * Must be called from a background thread after owner authentication. A new
     * persisted job requires a fresh proof-bound write session. A matching existing
     * job is reused without minting throwaway sessions; JobService revalidates the
     * live session and grant immediately before processing each batch.
     */
    @Synchronized
    fun schedule(context: Context, ownerScopeId: String, forceRecheck: Boolean = false): Boolean {
        val app = context.applicationContext
        val scheduler = jobSchedulerFactory(app)
        require(ownerScopeId.isNotBlank() && ownerScopeId.length <= 128)
        val currentOwnerScopeId = OwnerContextStore(app).currentOwnerScopeId()
        val existing = scheduler.allPendingJobs.firstOrNull { it.id == JOB_ID }
        if (currentOwnerScopeId != ownerScopeId) {
            // A delayed caller for the previous owner must not cancel a replacement owner's job.
            if (currentOwnerScopeId == null ||
                existing?.extras?.getString(OWNER_SCOPE_ID_EXTRA) == ownerScopeId
            ) {
                scheduler.cancel(JOB_ID)
            }
            return false
        }
        val bridge = try { BridgeConnectionStore(app).load() } catch (_: Exception) { null }
        if (bridge == null) {
            if (existing?.extras?.getString(OWNER_SCOPE_ID_EXTRA) == ownerScopeId) {
                scheduler.cancel(JOB_ID)
            }
            return false
        }

        if (shouldReuseExistingJob(existing, ownerScopeId, bridge.deviceId)) return true
        // A job bound to a different owner or pairing must never survive a rebind.
        if (existing != null) scheduler.cancel(JOB_ID)

        if (forceRecheck) clearWriteGrantDenial(app)
        else if (isWriteGrantDenied(app, ownerScopeId, bridge.deviceId)) return false

        val runtime = try {
            OutboxSyncRuntimeRegistry.factory?.create(app, ownerScopeId, bridge.deviceId)
        } catch (_: Exception) {
            null
        } ?: return false

        var validated = false
        var closed = false
        try {
            runtime.validateReady()
            validated = true
        } catch (error: BridgeHttpException) {
            if (error.statusCode == 401) {
                try { OwnerContextStore(app).clearIfCurrent(ownerScopeId, bridge) } catch (_: Exception) { }
            } else if (error.statusCode == 403) {
                markWriteGrantDeniedIfCurrent(app, ownerScopeId, bridge)
            }
            // Network/5xx and other transient failures are not cached as permission denials.
        } catch (_: DeviceWriteGrantDeniedException) {
            markWriteGrantDenied(app, ownerScopeId, bridge.deviceId)
        } catch (_: Exception) {
            // A failed preflight must never register background network work.
        } finally {
            try {
                runtime.close()
                closed = true
            } catch (_: Exception) {
                // A cleanup failure is a failed preflight; do not schedule work
                // while runtime resources may still be held.
            }
        }
        if (!validated || !closed) return false

        val extras = PersistableBundle().apply {
            putString(OWNER_SCOPE_ID_EXTRA, ownerScopeId)
            putString(DEVICE_ID_EXTRA, bridge.deviceId)
        }
        val job = JobInfo.Builder(JOB_ID, ComponentName(app, OutboxSyncJobService::class.java))
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setBackoffCriteria(BACKOFF_MILLIS, JobInfo.BACKOFF_POLICY_EXPONENTIAL)
            .setPersisted(true)
            .setExtras(extras)
            .build()
        return scheduler.schedule(job) == JobScheduler.RESULT_SUCCESS
    }

    internal fun shouldReuseExistingJob(existing: JobInfo?, ownerScopeId: String, deviceId: String): Boolean =
        existing != null &&
            existing.isPersisted &&
            existing.networkType == JobInfo.NETWORK_TYPE_ANY &&
            existing.backoffPolicy == JobInfo.BACKOFF_POLICY_EXPONENTIAL &&
            existing.extras.getString(OWNER_SCOPE_ID_EXTRA) == ownerScopeId &&
            existing.extras.getString(DEVICE_ID_EXTRA) == deviceId

    internal fun isWriteGrantDenied(context: Context, ownerScopeId: String, deviceId: String): Boolean {
        val preferences = context.applicationContext.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)
        return preferences.getString(WRITE_DENIED_OWNER_SCOPE, null) == ownerScopeId &&
            preferences.getString(WRITE_DENIED_DEVICE_ID, null) == deviceId
    }

    internal fun markWriteGrantDenied(context: Context, ownerScopeId: String, deviceId: String) {
        context.applicationContext.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE).edit()
            .putString(WRITE_DENIED_OWNER_SCOPE, ownerScopeId)
            .putString(WRITE_DENIED_DEVICE_ID, deviceId)
            .commit()
    }

    internal fun clearWriteGrantDenial(context: Context) {
        context.applicationContext.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE).edit()
            .remove(WRITE_DENIED_OWNER_SCOPE)
            .remove(WRITE_DENIED_DEVICE_ID)
            .commit()
    }

    internal fun markWriteGrantDeniedIfCurrent(
        context: Context,
        ownerScopeId: String,
        expectedConnection: com.glafira.mobile.bridge.BridgeConnection,
    ): Boolean = synchronized(this) {
        val app = context.applicationContext
        val currentConnection = try { BridgeConnectionStore(app).load() } catch (_: Exception) { null }
        if (OwnerContextStore(app).currentOwnerScopeId() != ownerScopeId ||
            currentConnection != expectedConnection
        ) return@synchronized false
        markWriteGrantDenied(app, ownerScopeId, expectedConnection.deviceId)
        cancel(app)
        true
    }

    /** Serialize pairing replacement with authenticated owner-scope persistence. */
    internal fun <T> withPairingMutation(action: () -> T): T = synchronized(this) {
        action()
    }

    @Synchronized
    fun cancel(context: Context) {
        val scheduler = jobSchedulerFactory(context.applicationContext)
        scheduler.cancel(JOB_ID)
    }

    /**
     * Serialize background scheduling with metadata removal. If cancellation fails,
     * the metadata mutation is not run; if scheduling was already in progress, it
     * completes before cancellation, and if it starts later it sees cleared state.
     */
    fun cancelBeforeMetadataClear(context: Context, clearMetadata: () -> Unit) {
        cancelBeforeMetadataClearIf(context, { true }, clearMetadata)
    }

    /** Cancel and mutate owner metadata atomically only while the expected binding is current. */
    fun cancelBeforeMetadataClearIf(
        context: Context,
        shouldClear: () -> Boolean,
        clearMetadata: () -> Unit,
    ): Boolean = synchronized(this) {
        if (!shouldClear()) return@synchronized false
        cancel(context)
        clearMetadata()
        true
    }

    /** Cancel a persisted job only if the caller still owns its binding. */
    fun cancelIfCurrent(context: Context, shouldCancel: () -> Boolean): Boolean = synchronized(this) {
        if (!shouldCancel()) return@synchronized false
        cancel(context)
        true
    }

    fun cancelOnLogout(context: Context) = cancel(context)
    fun cancelOnPairingRemoval(context: Context) = cancel(context)
    fun cancelOnDeviceRevocation(context: Context) = cancel(context)
}
