package com.glafira.mobile.sync

import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.ComponentName
import android.content.Context
import com.glafira.mobile.bridge.BridgeConnectionStore

/** Native Android scheduler; one stable ID replaces rather than duplicates the job. */
class OutboxSyncScheduler(context: Context) {
    private val appContext = context.applicationContext

    fun scheduleIfEligible(): Boolean {
        val ownerId = LocalOwnerContextStore(appContext).loadOwnerId()
            ?: return cancelAndReturnFalse()
        val connection = try {
            BridgeConnectionStore(appContext).load()
        } catch (_: Exception) {
            null
        } ?: return cancelAndReturnFalse()
        if (!DeviceApprovalStore(appContext).isApprovedForOperations(connection.deviceId)) {
            return cancelAndReturnFalse()
        }

        val store = try {
            OutboxStore(appContext)
        } catch (_: Exception) {
            return false
        }
        val pending = try {
            store.pendingCount(ownerId)
        } catch (_: Exception) {
            return false
        } finally {
            store.close()
        }
        if (pending <= 0) return cancelAndReturnFalse()

        val scheduler = appContext.getSystemService(JobScheduler::class.java)
            ?: return false
        val job = JobInfo.Builder(
            JOB_ID,
            ComponentName(appContext, OutboxSyncJobService::class.java),
        )
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setBackoffCriteria(MIN_BACKOFF_MILLIS, JobInfo.BACKOFF_POLICY_EXPONENTIAL)
            .setPersisted(true)
            .build()
        return scheduler.schedule(job) == JobScheduler.RESULT_SUCCESS
    }

    fun cancel() = cancel(appContext)

    private fun cancelAndReturnFalse(): Boolean {
        cancel(appContext)
        return false
    }

    companion object {
        const val JOB_ID = 0x474C41
        private const val MIN_BACKOFF_MILLIS = 30_000L

        fun cancel(context: Context) {
            context.applicationContext.getSystemService(JobScheduler::class.java)?.cancel(JOB_ID)
        }
    }
}
