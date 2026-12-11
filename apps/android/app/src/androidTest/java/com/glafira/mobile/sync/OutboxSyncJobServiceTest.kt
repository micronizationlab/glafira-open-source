package com.glafira.mobile.sync

import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.ComponentName
import android.content.Context
import android.os.PersistableBundle
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.glafira.mobile.bridge.DeviceIdentityException
import org.junit.After
import org.junit.Assert.assertEquals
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
    fun reEnrollmentRequiredFinishesCurrentJobWithoutRetry() {
        val runStarted = CountDownLatch(1)
        val runtimeClosed = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch(): OutboxSyncSummary {
                    runStarted.countDown()
                    throw DeviceIdentityException.ReEnrollmentRequired(
                        "owner-authorized device re-enrollment is required",
                    )
                }
                override fun close() {
                    runtimeClosed.countDown()
                }
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime did not reach the permanent identity failure", runStarted.await(15, TimeUnit.SECONDS))
        assertTrue("runtime was not closed after the permanent identity failure", runtimeClosed.await(15, TimeUnit.SECONDS))
        assertTrue("job completion did not settle", awaitNoPendingJob())
        assertTrue(
            "re-enrollment-required identity failure must not be retried",
            scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID },
        )
    }

    @Test
    fun transientIdentityStorageFailureRetainsPlatformRetry() {
        val runStarted = CountDownLatch(1)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() = Unit
                override fun runBatch(): OutboxSyncSummary {
                    runStarted.countDown()
                    throw DeviceIdentityException.StorageFailure("temporary identity storage failure")
                }
                override fun close() = Unit
            }
        }

        scheduleImmediateJob()
        assertTrue("runtime did not reach the transient identity storage failure", runStarted.await(15, TimeUnit.SECONDS))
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
        val deadline = SystemClock.elapsedRealtime() + TimeUnit.SECONDS.toMillis(2)
        while (SystemClock.elapsedRealtime() < deadline) {
            if (scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID }) {
                SystemClock.sleep(250)
                return scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID }
            }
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

    private fun scheduleImmediateJob() {
        val extras = PersistableBundle().apply {
            putString(OutboxSyncScheduler.OWNER_ID_EXTRA, "owner-jobscheduler-test")
            putString(OutboxSyncScheduler.DEVICE_ID_EXTRA, "device-jobscheduler-test")
        }
        val job = JobInfo.Builder(
            OutboxSyncScheduler.JOB_ID,
            ComponentName(context, OutboxSyncJobService::class.java),
        )
            .setBackoffCriteria(30_000L, JobInfo.BACKOFF_POLICY_EXPONENTIAL)
            .setOverrideDeadline(0L)
            .setExtras(extras)
            .build()
        assertEquals(JobScheduler.RESULT_SUCCESS, scheduler.schedule(job))
    }
}
