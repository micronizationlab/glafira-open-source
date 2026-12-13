package com.glafira.mobile.sync

import android.app.job.JobParameters
import android.app.job.JobService
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.FutureTask

class OutboxSyncJobService : JobService() {
    companion object {
        private val lifecycleLock = Any()
        private val running = ConcurrentHashMap<Int, RunningExecution>()

        internal fun hasReusableExecution(jobId: Int, ownerId: String, deviceId: String): Boolean =
            synchronized(lifecycleLock) {
                val execution = running[jobId] ?: return@synchronized false
                execution.ownerId == ownerId &&
                    execution.deviceId == deviceId &&
                    !execution.stopped &&
                    !execution.permanentFailure
            }
    }

    private val executor = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "glafira-outbox-jobscheduler").apply { isDaemon = true }
    }

    override fun onStartJob(params: JobParameters): Boolean {
        if (params.jobId != OutboxSyncScheduler.JOB_ID) return false
        val ownerId = params.extras.getString(OutboxSyncScheduler.OWNER_SCOPE_ID_EXTRA) ?: return false
        val deviceId = params.extras.getString(OutboxSyncScheduler.DEVICE_ID_EXTRA) ?: return false
        val factory = OutboxSyncRuntimeRegistry.factory ?: return false
        val execution = RunningExecution(ownerId, deviceId)
        val future = FutureTask<Void> {
            var reschedule = false
            var permanentlyUnsupported = false
            var runtime: OutboxSyncRuntime? = null
            try {
                runtime = try {
                    factory.create(applicationContext, ownerId, deviceId)
                } catch (_: com.glafira.mobile.bridge.DeviceIdentityException.ReEnrollmentRequired) {
                    // The non-exportable device identity cannot recover by retrying.
                    // Complete only this current execution; the owner must re-enroll.
                    execution.permanentFailure = true
                    null
                } catch (_: com.glafira.mobile.bridge.DeviceIdentityException.Unsupported) {
                    permanentlyUnsupported = true
                    execution.permanentFailure = true
                    null
                } catch (_: SecurityException) {
                    // Terminal state belongs to this execution; never cancel the shared job ID.
                    execution.permanentFailure = true
                    null
                } catch (_: IllegalStateException) {
                    // Missing owner/pairing state is permanent until explicit owner recovery.
                    execution.permanentFailure = true
                    null
                } catch (_: IllegalArgumentException) {
                    // A changed or malformed owner/device context must fail closed.
                    execution.permanentFailure = true
                    null
                } catch (_: Exception) {
                    // Runtime construction can fail transiently (for example, while the
                    // local database is temporarily unavailable). Keep the durable job.
                    reschedule = true
                    null
                }
                if (runtime != null) {
                    reschedule = runtime.runBatch().deferred > 0
                    execution.permanentFailure = runtime.isPermanentFailure()
                    if (execution.permanentFailure) reschedule = false
                } else if (!reschedule && !permanentlyUnsupported) {
                    // A factory that declines to create a runtime is terminal for this
                    // execution. jobFinished(false) completes it without global cancellation.
                    execution.permanentFailure = true
                }
            } catch (_: com.glafira.mobile.bridge.DeviceIdentityException.ReEnrollmentRequired) {
                // The JobService completes only the still-current execution below.
                execution.permanentFailure = true
                reschedule = false
            } catch (_: com.glafira.mobile.bridge.DeviceIdentityException.Unsupported) {
                permanentlyUnsupported = true
                execution.permanentFailure = true
                reschedule = false
            } catch (_: SecurityException) {
                execution.permanentFailure = true
                reschedule = false
            } catch (_: IllegalStateException) {
                execution.permanentFailure = true
                reschedule = false
            } catch (_: IllegalArgumentException) {
                execution.permanentFailure = true
                reschedule = false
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
                    if (!permanentlyUnsupported && !execution.permanentFailure) reschedule = true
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
        return synchronized(lifecycleLock) {
            val execution = running[params.jobId] ?: return@synchronized false
            execution.stopped = true
            running.remove(params.jobId, execution)
            execution.future?.cancel(true)
            !execution.permanentFailure
        }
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

    private class RunningExecution(
        val ownerId: String,
        val deviceId: String,
    ) {
        @Volatile
        var stopped: Boolean = false

        @Volatile
        var permanentFailure: Boolean = false

        @Volatile
        var future: Future<*>? = null
    }
}
