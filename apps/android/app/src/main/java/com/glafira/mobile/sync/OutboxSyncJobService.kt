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
    private val lifecycleLock = Any()
    private val running = ConcurrentHashMap<Int, RunningExecution>()

    override fun onStartJob(params: JobParameters): Boolean {
        if (params.jobId != OutboxSyncScheduler.JOB_ID) return false
        val ownerId = params.extras.getString(OutboxSyncScheduler.OWNER_ID_EXTRA) ?: return false
        val deviceId = params.extras.getString(OutboxSyncScheduler.DEVICE_ID_EXTRA) ?: return false
        val factory = OutboxSyncRuntimeRegistry.factory ?: return false
        val execution = RunningExecution()
        val future = FutureTask<Void> {
            var reschedule = false
            var runtime: OutboxSyncRuntime? = null
            try {
                runtime = try {
                    factory.create(applicationContext, ownerId, deviceId)
                } catch (error: SecurityException) {
                    /* JobService completion is execution-scoped; never cancel the shared job ID here. */
                    null
                } catch (error: IllegalStateException) {
                    // Missing owner/pairing state is permanent until the owner explicitly
                    // restores the local context; do not keep a persisted job retrying it.
                    /* JobService completion is execution-scoped; never cancel the shared job ID here. */
                    null
                } catch (error: IllegalArgumentException) {
                    // A changed or malformed owner/device context must fail closed.
                    /* JobService completion is execution-scoped; never cancel the shared job ID here. */
                    null
                } catch (_: Exception) {
                    // Runtime construction can fail transiently (for example, while the
                    // local database is temporarily unavailable). Keep the durable job.
                    reschedule = true
                    null
                }
                if (runtime != null) {
                    reschedule = runtime.runBatch().deferred > 0
                } else if (!reschedule) {
                    // A factory that explicitly declines to create a runtime represents
                    // unavailable owner/device state, not a transient batch failure.
                    /* JobService completion is execution-scoped; never cancel the shared job ID here. */
                }
            } catch (error: SecurityException) {
                /* JobService completion is execution-scoped; never cancel the shared job ID here. */
            } catch (error: IllegalStateException) {
                /* JobService completion is execution-scoped; never cancel the shared job ID here. */
            } catch (error: IllegalArgumentException) {
                /* JobService completion is execution-scoped; never cancel the shared job ID here. */
            } catch (_: Exception) {
                // A failed batch cannot prove that all durable rows were acknowledged.
                // Retain the persisted job and let JobScheduler apply its bounded backoff.
                reschedule = true
            } finally {
                try {
                    runtime?.close()
                } catch (_: Exception) {
                    // Closing a runtime must never strand the service lifecycle. A retry
                    // is safe because the outbox only removes rows after durable receipts.
                    reschedule = true
                } finally {
                    synchronized(lifecycleLock) {
                        if (running[params.jobId] === execution) {
                            running.remove(params.jobId, execution)
                            if (!execution.stopped && !Thread.currentThread().isInterrupted) {
                                jobFinished(params, reschedule)
                            }
                        }
                    }
                }
            }
            null
        }
        execution.future = future
        synchronized(lifecycleLock) {
            if (running.putIfAbsent(params.jobId, execution) != null) {
                future.cancel(true)
                return false
            }
        }
        executor.execute(future)
        return true
    }

    override fun onStopJob(params: JobParameters): Boolean {
        synchronized(lifecycleLock) {
            val execution = running[params.jobId] ?: return true
            execution.stopped = true
            running.remove(params.jobId, execution)
            execution.future?.cancel(true)
        }
        return true
    }

    override fun onDestroy() {
        synchronized(lifecycleLock) {
            running.values.forEach { execution ->
                execution.stopped = true
                execution.future?.cancel(true)
            }
            running.clear()
        }
        executor.shutdownNow()
        super.onDestroy()
    }

    private class RunningExecution {
        @Volatile
        var stopped: Boolean = false

        @Volatile
        var future: Future<*>? = null
    }
}
