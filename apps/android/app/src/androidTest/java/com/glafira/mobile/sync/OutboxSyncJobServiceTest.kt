package com.glafira.mobile.sync

import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.ComponentName
import android.content.Context
import android.os.PersistableBundle
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.glafira.mobile.bridge.DeviceIdentityException
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

@RunWith(AndroidJUnit4::class)
class OutboxSyncJobServiceTest {
    private lateinit var context: Context
    private lateinit var scheduler: JobScheduler

    @Before
    fun setUp() {
        context = InstrumentationRegistry.getInstrumentation().targetContext
        scheduler = context.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler
        scheduler.cancel(OutboxSyncScheduler.JOB_ID)
    }

    @After
    fun tearDown() {
        scheduler.cancel(OutboxSyncScheduler.JOB_ID)
        OutboxSyncRuntimeRegistry.factory = null
    }

    @Test
    fun stoppedExecutionCannotRemoveRestartedJobAndDeferredBatchIsRescheduled() {
        val firstStarted = CountDownLatch(1)
        val secondStarted = CountDownLatch(1)
        val firstClosed = CountDownLatch(1)
        val secondClosed = CountDownLatch(1)
        val runs = AtomicInteger()
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            val runNumber = runs.incrementAndGet()
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit

                override fun runBatch(): OutboxSyncSummary {
                    if (runNumber == 1) {
                        firstStarted.countDown()
                        // JobScheduler cancellation interrupts this wait. The old
                        // execution must finish without removing the replacement.
                        CountDownLatch(1).await()
                    } else {
                        secondStarted.countDown()
                    }
                    return OutboxSyncSummary(1, 0, 0, 0, 1)
                }

                override fun close() {
                    if (runNumber == 1) firstClosed.countDown() else secondClosed.countDown()
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("first JobService execution did not start", firstStarted.await(15, TimeUnit.SECONDS))
        val activeJob = scheduler.allPendingJobs.firstOrNull { it.id == OutboxSyncScheduler.JOB_ID }
        assertTrue(
            "active matching execution should allow job reuse",
            OutboxSyncScheduler.shouldReuseExistingJob(
                activeJob, "owner-jobscheduler-test", "device-jobscheduler-test",
            ),
        )

        // This invokes the real JobService.onStopJob callback for the running job.
        scheduler.cancel(OutboxSyncScheduler.JOB_ID)
        assertTrue("stopped execution did not close its runtime", firstClosed.await(15, TimeUnit.SECONDS))

        scheduleImmediateJob()
        assertTrue("replacement JobService execution did not start", secondStarted.await(15, TimeUnit.SECONDS))
        assertTrue("replacement runtime did not close", secondClosed.await(15, TimeUnit.SECONDS))
        assertEquals(2, runs.get())

        // A deferred result is reported through jobFinished(params, true). The
        // platform must therefore retain a pending retry for the same job identity.
        assertTrue(
            "replacement execution was lost or not rescheduled",
            scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID },
        )
    }


    @Test
    fun stoppedExecutionPermanentFailureCannotCancelReplacementJob() {
        val firstStarted = CountDownLatch(1)
        val firstInterrupted = CountDownLatch(1)
        val releaseFirst = CountDownLatch(1)
        val firstClosed = CountDownLatch(1)
        val secondStarted = CountDownLatch(1)
        val secondClosed = CountDownLatch(1)
        val runs = AtomicInteger()
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            val runNumber = runs.incrementAndGet()
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit

                override fun runBatch(): OutboxSyncSummary {
                    if (runNumber == 1) {
                        firstStarted.countDown()
                        try {
                            releaseFirst.await()
                        } catch (_: InterruptedException) {
                            firstInterrupted.countDown()
                            Thread.interrupted()
                            releaseFirst.await()
                        }
                        throw IllegalStateException("stale execution observed changed owner context")
                    }
                    secondStarted.countDown()
                    return OutboxSyncSummary(1, 0, 0, 0, 1)
                }

                override fun close() {
                    if (runNumber == 1) firstClosed.countDown() else secondClosed.countDown()
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("first execution did not start", firstStarted.await(15, TimeUnit.SECONDS))
        scheduler.cancel(OutboxSyncScheduler.JOB_ID)
        assertTrue("first execution was not interrupted by stop", firstInterrupted.await(15, TimeUnit.SECONDS))

        // onStopJob has removed the old execution. Schedule the replacement while
        // the old worker is still blocked and can still report a permanent failure.
        scheduleDelayedJob()
        assertTrue(
            "replacement was not registered before the stale worker resumed",
            scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID },
        )
        releaseFirst.countDown()

        assertTrue("stale execution did not close", firstClosed.await(15, TimeUnit.SECONDS))
        assertTrue(
            "stale permanent failure cancelled the pending replacement",
            scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID },
        )

        // Now make the same replacement eligible immediately and prove it executes.
        scheduleImmediateJob()
        assertTrue("replacement execution did not start", secondStarted.await(15, TimeUnit.SECONDS))
        assertTrue("replacement runtime did not close", secondClosed.await(15, TimeUnit.SECONDS))
        assertEquals(2, runs.get())
        assertTrue(
            "stale permanent failure cancelled the replacement retry",
            scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID },
        )
    }

    @Test
    fun reEnrollmentRequiredDuringRuntimeConstructionDoesNotReschedule() {
        val attempted = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            attempted.countDown()
            throw DeviceIdentityException.ReEnrollmentRequired("owner re-enrollment required")
        }

        scheduleImmediateJob()
        assertTrue("runtime factory was not called", attempted.await(15, TimeUnit.SECONDS))
        assertTrue(
            "permanent re-enrollment state was incorrectly rescheduled",
            awaitNoPendingJob(),
        )
    }

    @Test
    fun reEnrollmentRequiredDuringBatchDoesNotReschedule() {
        val attempted = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch(): OutboxSyncSummary {
                    attempted.countDown()
                    throw DeviceIdentityException.ReEnrollmentRequired("owner re-enrollment required")
                }
                override fun close() = Unit
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime batch was not called", attempted.await(15, TimeUnit.SECONDS))
        assertTrue(
            "permanent re-enrollment state from batch was incorrectly rescheduled",
            awaitNoPendingJob(),
        )
    }

    @Test
    fun transientRuntimeConstructionFailureRetainsPlatformRetry() {
        val attempted = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            attempted.countDown()
            throw java.io.IOException("temporary local runtime construction failure")
        }

        scheduleImmediateJob()
        assertTrue("runtime factory was not called", attempted.await(15, TimeUnit.SECONDS))
        assertTrue("transient construction failure did not retain the job", awaitPendingRetry())
    }

    @Test
    fun recoveredOwnerDoesNotReuseTerminalJobWhileCleanupIsStillRunning() {
        val closeStarted = CountDownLatch(1)
        val releaseClose = CountDownLatch(1)
        val closeFinished = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                override fun isPermanentFailure() = true
                override fun close() {
                    closeStarted.countDown()
                    while (true) {
                        try {
                            releaseClose.await()
                            break
                        } catch (_: InterruptedException) {
                            // Keep the terminal cleanup window open for the recovery schedule.
                        }
                    }
                    closeFinished.countDown()
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("terminal runtime cleanup did not start", closeStarted.await(15, TimeUnit.SECONDS))
        val existing = scheduler.allPendingJobs.firstOrNull { it.id == OutboxSyncScheduler.JOB_ID }
        assertTrue("terminal job disappeared before recovery scheduling", existing != null)
        assertFalse(
            "a terminal execution must not coalesce with an owner recovery schedule",
            OutboxSyncScheduler.shouldReuseExistingJob(
                existing, "owner-jobscheduler-test", "device-jobscheduler-test",
            ),
        )

        scheduleDelayedJob()
        assertTrue(
            "replacement job was not registered during terminal cleanup",
            scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID },
        )
        releaseClose.countDown()
        assertTrue("terminal runtime cleanup did not finish", closeFinished.await(15, TimeUnit.SECONDS))
        assertTrue(
            "terminal cleanup removed the replacement job",
            scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID },
        )
    }

    @Test
    fun permanentFailureIsNotRescheduledWhenRuntimeCloseAlsoFails() {
        val closeCalled = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch(): OutboxSyncSummary {
                    throw IllegalStateException("owner context requires explicit recovery")
                }
                override fun close() {
                    closeCalled.countDown()
                    throw java.io.IOException("secondary close failure")
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime was not closed after permanent failure", closeCalled.await(15, TimeUnit.SECONDS))
        assertTrue("permanent failure was incorrectly rescheduled after close failure", awaitNoPendingJob())
    }

    @Test
    fun permanentRuntimeResultIsNotRescheduledWhenCloseAlsoFails() {
        val closeCalled = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                override fun isPermanentFailure() = true
                override fun close() {
                    closeCalled.countDown()
                    throw java.io.IOException("secondary close failure")
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime was not closed after permanent auth result", closeCalled.await(15, TimeUnit.SECONDS))
        assertTrue("permanent auth failure was incorrectly rescheduled after close failure", awaitNoPendingJob())
    }

    @Test
    fun stopDuringPermanentFailureCleanupDoesNotRequestAnotherRetry() {
        val closeCalled = CountDownLatch(1)
        val releaseClose = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                override fun isPermanentFailure() = true
                override fun close() {
                    closeCalled.countDown()
                    while (true) {
                        try {
                            releaseClose.await()
                            break
                        } catch (_: InterruptedException) {
                            // Hold the cleanup window open while JobScheduler invokes onStopJob.
                        }
                    }
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime cleanup did not start", closeCalled.await(15, TimeUnit.SECONDS))
        scheduler.cancel(OutboxSyncScheduler.JOB_ID)
        releaseClose.countDown()
        assertTrue("runtime cleanup did not finish", awaitNoPendingJob())
    }

    @Test
    fun unsupportedIdentityDoesNotCancelAReplacementJob() {
        val attempted = CountDownLatch(1)
        val release = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            attempted.countDown()
            release.await(15, TimeUnit.SECONDS)
            throw DeviceIdentityException.Unsupported("Ed25519 Keystore is not supported")
        }

        scheduleImmediateJob()
        assertTrue("runtime factory was not called", attempted.await(15, TimeUnit.SECONDS))
        // Replace the scheduled work while the old execution is still in flight.
        scheduleImmediateJob()
        release.countDown()
        assertTrue(
            "stale unsupported execution cancelled the replacement job",
            awaitPendingRetry(),
        )
    }

    @Test
    fun transientIdentityStorageFailureRetainsPlatformRetry() {
        val attempted = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            attempted.countDown()
            throw DeviceIdentityException.StorageFailure("temporary Keystore storage failure")
        }

        scheduleImmediateJob()
        assertTrue("runtime factory was not called", attempted.await(15, TimeUnit.SECONDS))
        assertTrue("transient identity storage failure did not retain retry", awaitPendingRetry())
    }

    @Test
    fun runtimeCloseFailureStillCompletesAndRequestsRetry() {
        val closeCalled = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                override fun close() {
                    closeCalled.countDown()
                    throw java.io.IOException("temporary runtime close failure")
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime was not closed", closeCalled.await(15, TimeUnit.SECONDS))
        assertTrue("close failure skipped job completion/retry", awaitPendingRetry())
    }

    private fun awaitNoPendingJob(): Boolean {
        val deadline = SystemClock.elapsedRealtime() + TimeUnit.SECONDS.toMillis(15)
        while (SystemClock.elapsedRealtime() < deadline) {
            if (scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID }) return true
            SystemClock.sleep(50)
        }
        return scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID }
    }

    private fun awaitPendingRetry(): Boolean {
        val deadline = SystemClock.elapsedRealtime() + TimeUnit.SECONDS.toMillis(15)
        while (SystemClock.elapsedRealtime() < deadline) {
            if (scheduler.allPendingJobs.any { it.id == OutboxSyncScheduler.JOB_ID }) return true
            SystemClock.sleep(50)
        }
        return false
    }

    private fun scheduleDelayedJob() {
        val extras = PersistableBundle().apply {
            putString(OutboxSyncScheduler.OWNER_ID_EXTRA, "owner-jobscheduler-test")
            putString(OutboxSyncScheduler.DEVICE_ID_EXTRA, "device-jobscheduler-test")
        }
        val job = JobInfo.Builder(
            OutboxSyncScheduler.JOB_ID,
            ComponentName(context, OutboxSyncJobService::class.java),
        )
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setBackoffCriteria(30_000L, JobInfo.BACKOFF_POLICY_EXPONENTIAL)
            .setPersisted(true)
            .setMinimumLatency(60_000L)
            .setExtras(extras)
            .build()
        assertEquals(JobScheduler.RESULT_SUCCESS, scheduler.schedule(job))
    }

    private fun scheduleImmediateJob() {
        val extras = PersistableBundle().apply {
            putString(OutboxSyncScheduler.OWNER_ID_EXTRA, "owner-jobscheduler-test")
            putString(OutboxSyncScheduler.DEVICE_ID_EXTRA, "device-jobscheduler-test")
        }
        val job = JobInfo.Builder(
            OutboxSyncScheduler.JOB_ID,
            ComponentName(context, OutboxSyncJobService::class.java),
        )
            .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
            .setBackoffCriteria(30_000L, JobInfo.BACKOFF_POLICY_EXPONENTIAL)
            .setPersisted(true)
            .setOverrideDeadline(0L)
            .setExtras(extras)
            .build()
        assertEquals(JobScheduler.RESULT_SUCCESS, scheduler.schedule(job))
    }
}
