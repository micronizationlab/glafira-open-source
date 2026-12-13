package com.glafira.mobile.sync

import android.app.job.JobInfo
import android.app.job.JobScheduler
import android.content.Context
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.OwnerContextStore
import com.glafira.mobile.bridge.PairingQrPayload
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.time.Instant

@RunWith(AndroidJUnit4::class)
class OutboxSyncSchedulerTest {
    private lateinit var context: Context
    private lateinit var scheduler: JobScheduler
    private lateinit var ownerStore: OwnerContextStore
    private lateinit var bridgeStore: BridgeConnectionStore
    private val ownerId = "owner_ABCDEFGHIJKLMNOPQRSTUVWXYZabcdef"
    private val deviceId = "device-01234567890123456789"

    @Before fun setUp() {
        context = InstrumentationRegistry.getInstrumentation().targetContext
        scheduler = context.getSystemService(Context.JOB_SCHEDULER_SERVICE) as JobScheduler
        OutboxSyncScheduler.cancel(context)
        ownerStore = OwnerContextStore(context).also { it.clear() }
        bridgeStore = BridgeConnectionStore(context).also { it.clear() }
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            FakeRuntime(ready = true)
        }
        ownerStore.saveAfterAuthenticatedSession(ownerId)
        bridgeStore.save(
            PairingQrPayload(
                bridgeUrl = "https://192.168.1.20:9443",
                certificateSha256 = "sha256:" + "ab".repeat(32),
                pairingCode = "A".repeat(48),
                challenge = "B".repeat(48),
                expiresAt = Instant.now().plusSeconds(120),
            ),
            deviceId,
        )
    }

    @After fun tearDown() {
        OutboxSyncScheduler.cancel(context)
        ownerStore.clear()
        bridgeStore.clear()
        OutboxSyncRuntimeRegistry.factory = null
    }

    @Test fun scheduleCreatesOnePersistedNetworkConstrainedJobAndReplacesIt() {
        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        val jobs = scheduler.allPendingJobs.filter { it.id == OutboxSyncScheduler.JOB_ID }
        assertEquals(1, jobs.size)
        assertTrue(jobs.single().isPersisted)
        assertEquals(JobInfo.NETWORK_TYPE_ANY, jobs.single().networkType)
        assertEquals(ownerId, jobs.single().extras.getString(OutboxSyncScheduler.OWNER_SCOPE_ID_EXTRA))
        assertEquals(deviceId, jobs.single().extras.getString(OutboxSyncScheduler.DEVICE_ID_EXTRA))
        assertEquals(JobInfo.BACKOFF_POLICY_EXPONENTIAL, jobs.single().backoffPolicy)
    }


    @Test fun existingMatchingJobIsReusedWithoutMintingAnotherDeviceSession() {
        val deterministicScheduler = FakeJobScheduler()
        val previousFactory = OutboxSyncScheduler.jobSchedulerFactory
        OutboxSyncScheduler.jobSchedulerFactory = { deterministicScheduler }
        try {
            assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
            var factoryCalls = 0
            val denied = FakeRuntime(ready = false)
            OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
                factoryCalls += 1
                denied
            }

            assertTrue(OutboxSyncScheduler.schedule(context, ownerId))

            assertEquals("A matching persisted job must not create a throwaway runtime", 0, factoryCalls)
            assertEquals(0, denied.closeCalls)
            assertEquals(1, deterministicScheduler.allPendingJobs.count { it.id == OutboxSyncScheduler.JOB_ID })
            assertEquals(1, deterministicScheduler.scheduleCalls)
            assertEquals(0, deterministicScheduler.cancelCalls)
        } finally {
            OutboxSyncScheduler.jobSchedulerFactory = previousFactory
        }
    }

    @Test fun existingMatchingJobIsRetainedAfterExactlyOneSuccessfulPreflight() {
        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        val original = scheduler.allPendingJobs.single { it.id == OutboxSyncScheduler.JOB_ID }
        val runtime = FakeRuntime(ready = true)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ -> runtime }

        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))

        assertEquals("An existing matching job must be reused without another preflight runtime", 0, runtime.closeCalls)
        val jobs = scheduler.allPendingJobs.filter { it.id == OutboxSyncScheduler.JOB_ID }
        assertEquals(1, jobs.size)
        assertEquals(original.id, jobs.single().id)
    }

    @Test fun delayedOldOwnerScheduleCannotCancelReplacementOwnersJob() {
        val replacementOwnerScope = "owner_0123456789abcdefghijklmnopqrstuv"
        val replacementDeviceId = "device-replacement-0123456789"

        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        ownerStore.clear()
        ownerStore.saveAfterAuthenticatedSession(replacementOwnerScope)
        bridgeStore.save(
            PairingQrPayload(
                bridgeUrl = "https://192.168.1.21:9443",
                certificateSha256 = "sha256:" + "cd".repeat(32),
                pairingCode = "E".repeat(48),
                challenge = "F".repeat(48),
                expiresAt = Instant.now().plusSeconds(120),
            ),
            replacementDeviceId,
        )
        assertTrue(OutboxSyncScheduler.schedule(context, replacementOwnerScope))

        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))

        val job = scheduler.allPendingJobs.single { it.id == OutboxSyncScheduler.JOB_ID }
        assertEquals(replacementOwnerScope, job.extras.getString(OutboxSyncScheduler.OWNER_SCOPE_ID_EXTRA))
        assertEquals(replacementDeviceId, job.extras.getString(OutboxSyncScheduler.DEVICE_ID_EXTRA))
    }

    @Test fun deniedWriteGrantIsCachedUntilExplicitRefresh() {
        var factoryCalls = 0
        var denied = true
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            factoryCalls += 1
            if (denied) {
                object : OutboxSyncRuntime {
                    override fun validateReady() { throw DeviceWriteGrantDeniedException() }
                    override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                    override fun close() = Unit
                }
            } else {
                FakeRuntime(ready = true)
            }
        }

        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))
        assertTrue(OutboxSyncScheduler.isWriteGrantDenied(context, ownerId, deviceId))
        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))
        assertEquals("A cached denial must not mint more sessions", 1, factoryCalls)

        denied = false
        assertTrue(OutboxSyncScheduler.schedule(context, ownerId, forceRecheck = true))
        assertEquals(2, factoryCalls)
        assertFalse(OutboxSyncScheduler.isWriteGrantDenied(context, ownerId, deviceId))
    }

    @Test fun stalePreflightUnauthorizedResponseCannotClearReplacementOwnerContext() {
        val replacementOwner = "owner_0123456789abcdefghijklmnopqrstuv"
        val replacementDevice = "device-replacement-0123456789"
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() {
                    ownerStore.clear()
                    bridgeStore.save(
                        PairingQrPayload(
                            bridgeUrl = "https://192.168.1.21:9443",
                            certificateSha256 = "sha256:" + "cd".repeat(32),
                            pairingCode = "E".repeat(48),
                            challenge = "F".repeat(48),
                            expiresAt = Instant.now().plusSeconds(120),
                        ),
                        replacementDevice,
                    )
                    ownerStore.saveAfterAuthenticatedSession(replacementOwner)
                    throw BridgeHttpException(401, "stale session")
                }
                override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                override fun close() = Unit
            }
        }

        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))

        assertEquals(replacementOwner, ownerStore.currentOwnerScopeId())
        assertEquals(replacementDevice, bridgeStore.load()?.deviceId)
    }

    @Test fun stalePreflightForbiddenResponseCannotPoisonReplacementWriteGrant() {
        val replacementOwner = "owner_0123456789abcdefghijklmnopqrstuv"
        val replacementDevice = "device-replacement-0123456789"
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            object : OutboxSyncRuntime {
                override fun validateReady() {
                    ownerStore.clear()
                    bridgeStore.save(
                        PairingQrPayload(
                            bridgeUrl = "https://192.168.1.21:9443",
                            certificateSha256 = "sha256:" + "cd".repeat(32),
                            pairingCode = "E".repeat(48),
                            challenge = "F".repeat(48),
                            expiresAt = Instant.now().plusSeconds(120),
                        ),
                        replacementDevice,
                    )
                    ownerStore.saveAfterAuthenticatedSession(replacementOwner)
                    throw BridgeHttpException(403, "stale permission response")
                }
                override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
                override fun close() = Unit
            }
        }

        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))

        assertEquals(replacementOwner, ownerStore.currentOwnerScopeId())
        assertFalse(OutboxSyncScheduler.isWriteGrantDenied(context, replacementOwner, replacementDevice))
    }

    @Test fun missingOwnerContextNeverSchedulesNetworkWork() {
        ownerStore.clear()
        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))
        assertTrue(scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID })
    }

    @Test fun unapprovedOrWriteScopeDeniedBridgeNeverSchedules() {
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ ->
            FakeRuntime(ready = false)
        }
        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))
        assertTrue(scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID })
    }

    @Test fun pairingRemovalAndLogoutCancelTheJobWithoutTouchingOutbox() {
        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        bridgeStore.clear()
        assertTrue(scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID })
        // The scheduler owns only a JobScheduler registration; it never opens or clears OutboxStore.
    }

    @Test fun ownerContextRemovalCancelsTheJob() {
        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        ownerStore.clear()
        assertTrue(scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID })
    }


    @Test fun preflightValidationFailureAndCloseFailureReturnsFalseAndClosesOnce() {
        val runtime = FakeRuntime(ready = false, closeFails = true)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ -> runtime }

        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))
        assertEquals(1, runtime.closeCalls)
        assertTrue(scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID })
    }

    @Test fun preflightCloseFailureAfterValidationDoesNotSchedule() {
        val runtime = FakeRuntime(ready = true, closeFails = true)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ -> runtime }

        assertFalse(OutboxSyncScheduler.schedule(context, ownerId))
        assertEquals(1, runtime.closeCalls)
        assertTrue(scheduler.allPendingJobs.none { it.id == OutboxSyncScheduler.JOB_ID })
    }

    @Test fun successfulPreflightClosesExactlyOnceAndSchedules() {
        val runtime = FakeRuntime(ready = true)
        OutboxSyncRuntimeRegistry.factory = OutboxSyncRuntimeFactory { _, _, _ -> runtime }

        assertTrue(OutboxSyncScheduler.schedule(context, ownerId))
        assertEquals(1, runtime.closeCalls)
        assertEquals(1, scheduler.allPendingJobs.count { it.id == OutboxSyncScheduler.JOB_ID })
    }

    private class FakeJobScheduler : OutboxJobScheduler {
        private val jobs = linkedMapOf<Int, JobInfo>()
        var scheduleCalls = 0
            private set
        var cancelCalls = 0
            private set

        override val allPendingJobs: List<JobInfo>
            get() = jobs.values.toList()

        override fun schedule(job: JobInfo): Int {
            scheduleCalls += 1
            jobs[job.id] = job
            return JobScheduler.RESULT_SUCCESS
        }

        override fun cancel(jobId: Int) {
            cancelCalls += 1
            jobs.remove(jobId)
        }
    }

    private class FakeRuntime(
        private val ready: Boolean,
        private val closeFails: Boolean = false,
    ) : OutboxSyncRuntime {
        var closeCalls = 0

        override fun validateReady() {
            check(ready) { "device session is not approved for operation delivery" }
        }
        override fun runBatch() = OutboxSyncSummary(0, 0, 0, 0, 0)
        override fun close() {
            closeCalls += 1
            if (closeFails) error("simulated runtime close failure")
        }
    }
}
