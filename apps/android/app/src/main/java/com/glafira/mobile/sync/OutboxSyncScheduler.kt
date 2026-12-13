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

    /**
     * Must be called from a background thread after owner authentication. A new
     * persisted job requires a fresh proof-bound write session. A matching existing
     * job is reused without minting throwaway sessions; JobService revalidates the
     * live session and grant immediately before processing each batch.
     */
    @Synchronized
    fun schedule(context: Context, ownerScopeId: String): Boolean {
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
                try { OwnerContextStore(app).clear() } catch (_: Exception) { }
            }
            // 403 is a permanent missing/revoked write grant. Network/5xx and other
            // transient failures leave no new job but must not erase a matching one.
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
