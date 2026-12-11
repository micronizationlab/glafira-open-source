package com.glafira.mobile.sync

import android.app.job.JobParameters
import android.app.job.JobService
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.FutureTask

class OutboxSyncJobService : JobService() {
    private val executor = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "glafira-outbox-jobscheduler").apply { isDaemon = true }
    }
    private val running = ConcurrentHashMap<Int, Future<*>>()

    override fun onStartJob(params: JobParameters): Boolean {
        if (params.jobId != OutboxSyncScheduler.JOB_ID) return false
        val ownerId = params.extras.getString(OutboxSyncScheduler.OWNER_ID_EXTRA) ?: return false
        val deviceId = params.extras.getString(OutboxSyncScheduler.DEVICE_ID_EXTRA) ?: return false
        val factory = OutboxSyncRuntimeRegistry.factory ?: return false
        val future = FutureTask<Void> {
            var reschedule = false
            val runtime = try {
                factory.create(applicationContext, ownerId, deviceId)
            } catch (_: Exception) {
                null
            }
            try {
                if (runtime != null) {
                    val summary = runtime.runBatch()
                    reschedule = summary.deferred > 0
                } else {
                    OutboxSyncScheduler.cancel(applicationContext)
                }
            } catch (_: Exception) {
                // A bounded batch never acknowledges on transport uncertainty. Let
                // JobScheduler retry only if the runtime could still reach the outbox.
                reschedule = false
            } finally {
                runtime?.close()
                running.remove(params.jobId)
                if (!Thread.currentThread().isInterrupted) jobFinished(params, reschedule)
            }
            null
        }
        val prior = running.putIfAbsent(params.jobId, future)
        if (prior != null) {
            future.cancel(true)
            return false
        }
        executor.execute(future)
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        running.remove(params.jobId)?.cancel(true)
        return true
    }

    override fun onDestroy() {
        running.values.forEach { it.cancel(true) }
        running.clear()
        executor.shutdownNow()
        super.onDestroy()
    }
}
