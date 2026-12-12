package com.glafira.mobile.sync

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.charset.StandardCharsets
import java.util.UUID

class OutboxSyncWorkerTest {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private val databaseNames = mutableListOf<String>()

    @After
    fun cleanDatabases() {
        databaseNames.forEach(context::deleteDatabase)
    }

    private fun store(): OutboxStore =
        OutboxStore(context, databaseName = ("sync-worker-" + UUID.randomUUID() + ".db").also(databaseNames::add))

    private fun operation(now: Long = 1_700_000_000_000L): OutboxOperation =
        OutboxOperation.create(
            operationId = "sync-op-001",
            idempotencyKey = "sync-idem-001",
            ownerId = "owner-001",
            deviceId = "device-001",
            sessionId = "session-001",
            domain = "tasks",
            aggregateId = "task-001",
            operationType = "task.create",
            schemaVersion = 1,
            payload = """{"title":"hello"}""".toByteArray(StandardCharsets.UTF_8),
            baseVersion = 0L,
            deviceSequence = 1L,
            createdAtEpochMillis = now,
            expiresAtEpochMillis = now + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
        )

    private fun receipt(
        operation: OutboxOperation,
        status: String = "applied",
        committedAt: String? = "2026-12-11T00:00:00Z",
        failureCode: String? = null,
        fingerprint: String? = operation.coreRequestFingerprintSha256(),
    ) = OperationReceipt(
        operationId = operation.operationId,
        idempotencyKey = operation.idempotencyKey,
        requestFingerprintSha256 = fingerprint,
        status = status,
        committedAt = committedAt,
        failureCode = failureCode,
    )

    private class FakeTransport(
        var submitResult: () -> OperationReceipt = {
            OperationReceipt("sync-op-001", "sync-idem-001", "9e57b6bc61ba8d64ec719da10ea097cb4bd750a1e5240bd3bd7dfed9ca614755", "applied", "2026-12-11T00:00:00Z", null)
        },
        var lookupResult: () -> OperationReceipt? = { null },
    ) : OperationTransport {
        var submissions = 0
        var lookups = 0

        override fun submit(operation: OutboxOperation): OperationReceipt {
            submissions += 1
            return submitResult()
        }

        override fun lookup(operation: OutboxOperation): OperationReceipt? {
            lookups += 1
            return lookupResult()
        }
    }

    @Test
    fun appliedDurableReceiptAcknowledgesExactOutboxEntry() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport()
        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()

        assertEquals(1, summary.acknowledged)
        assertEquals(1, summary.attempted)
        assertEquals(0, store.pendingCount())
        assertEquals(1, transport.submissions)
        store.close()
    }

    @Test
    fun lostPostResponseIsResolvedByStatusLookupWithoutDuplicatePost() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("connection lost", retryable = true) },
            lookupResult = {
                receipt(operation)
            },
        )

        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
        assertEquals(1, summary.acknowledged)
        assertEquals(1, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun oldAppliedReceiptCannotAcknowledgeReusedOperationIdentityWithDifferentContent() {
        val now = 1_700_000_000_100L
        val store = store()
        val oldOperation = operation()
        val newOperation = OutboxOperation.create(
            operationId = oldOperation.operationId,
            idempotencyKey = oldOperation.idempotencyKey,
            ownerId = oldOperation.ownerId,
            deviceId = oldOperation.deviceId,
            sessionId = oldOperation.sessionId,
            domain = oldOperation.domain,
            aggregateId = oldOperation.aggregateId,
            operationType = oldOperation.operationType,
            schemaVersion = oldOperation.schemaVersion,
            payload = """{"title":"different content"}""".toByteArray(StandardCharsets.UTF_8),
            baseVersion = oldOperation.baseVersion,
            deviceSequence = oldOperation.deviceSequence,
            createdAtEpochMillis = now,
            expiresAtEpochMillis = now + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
        )
        store.insert(newOperation, now)
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("identity conflict", httpStatus = 409) },
            lookupResult = { receipt(oldOperation) },
        )

        val summary = OutboxSyncWorker(store, transport, newOperation.ownerId, { now }).runBatch()

        assertEquals(1, summary.deferred)
        assertEquals(0, summary.acknowledged)
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun absentStatusAfterLostResponseAllowsOnlyOneSameIdentityRetry() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        var postCount = 0
        val transport = FakeTransport(
            submitResult = {
                if (postCount++ == 0) throw OperationTransportException("connection lost", retryable = true)
                receipt(operation)
            },
            lookupResult = { null },
        )

        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
        assertEquals(1, summary.acknowledged)
        assertEquals(2, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun cancellationAfterFirstPostFailureSkipsStatusLookupAndRetry() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        var stopped = false
        val transport = FakeTransport(
            submitResult = {
                stopped = true
                throw OperationTransportException("connection lost", retryable = true)
            },
            lookupResult = { null },
        )

        val summary = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now },
            shouldStop = { stopped },
        ).runBatch()

        assertEquals(1, summary.deferred)
        assertEquals(1, summary.attempted)
        assertEquals(1, transport.submissions)
        assertEquals(0, transport.lookups)
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun nextExecutionLooksUpUncertainPostBeforeRetryAfterCancellation() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        var stopped = false
        var postCount = 0
        val transport = FakeTransport(
            submitResult = {
                postCount += 1
                if (postCount == 1) {
                    stopped = true
                    throw OperationTransportException("connection lost", retryable = true)
                }
                receipt(operation)
            },
            lookupResult = { null },
        )

        val cancelled = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now },
            shouldStop = { stopped },
        ).runBatch()
        assertEquals(1, cancelled.deferred)
        assertEquals(1, transport.submissions)
        assertEquals(0, transport.lookups)
        assertEquals(1, store.pendingCount())

        stopped = false
        val resumed = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now + 2_000L },
            shouldStop = { stopped },
        ).runBatch()

        assertEquals(1, resumed.acknowledged)
        assertEquals(1, transport.lookups)
        assertEquals(2, transport.submissions)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun pendingReceiptDoesNotPermanentlyBlockBoundedSameIdentityRetry() {
        val first = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, first)
        var lookups = 0
        var submissions = 0
        val transport = FakeTransport(
            submitResult = {
                submissions += 1
                if (submissions == 1) throw OperationTransportException("connection lost", retryable = true)
                receipt(operation)
            },
            lookupResult = {
                lookups += 1
                if (lookups == 1) null
                else receipt(operation, status = "pending", committedAt = null)
            },
        )

        val firstRun = OutboxSyncWorker(store, transport, operation.ownerId, { first }).runBatch()
        assertEquals(1, firstRun.deferred)
        assertEquals(1, submissions)

        val beforeBackoff = OutboxSyncWorker(store, transport, operation.ownerId, { first + 1_000L }).runBatch()
        assertEquals(1, beforeBackoff.deferred)
        assertEquals(1, submissions)

        val afterBackoff = OutboxSyncWorker(store, transport, operation.ownerId, { first + 2_000L }).runBatch()
        assertEquals(1, afterBackoff.acknowledged)
        assertEquals(2, submissions)
        assertEquals(3, lookups)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun operationExpiredDuringLookupIsQuarantinedWithoutAnotherPost() {
        val first = 1_700_000_000_100L
        val created = first - OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS + 1_000L
        val store = store()
        val operation = operation(created)
        store.insert(operation, first)
        var currentTime = first
        var stop = false
        var submissions = 0
        var lookups = 0
        val transport = FakeTransport(
            submitResult = {
                submissions += 1
                stop = true
                throw OperationTransportException("connection lost", retryable = true)
            },
            lookupResult = {
                lookups += 1
                currentTime = operation.expiresAtEpochMillis
                null
            },
        )
        val initial = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { currentTime },
            shouldStop = { stop },
        ).runBatch()
        assertEquals(1, initial.deferred)
        assertEquals(1, submissions)
        assertEquals(0, lookups)

        stop = false
        currentTime = first + 500L
        val resumed = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { currentTime },
        ).runBatch()
        assertEquals(1, resumed.quarantined)
        assertEquals(1, submissions)
        assertEquals(2, lookups)
        assertEquals("retry_horizon_expired_unknown", store.listQuarantined(operation.ownerId).single().reason)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun cancellationObservedInsideRetryPersistenceRollsBackTransaction() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        var stopChecks = 0
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("connection lost", retryable = true) },
            lookupResult = { null },
        )

        val summary = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now },
            maxAttempts = 2,
            shouldStop = {
                stopChecks += 1
                stopChecks >= 5
            },
        ).runBatch()

        assertEquals(1, summary.deferred)
        assertEquals(1, summary.attempted)
        assertEquals(1, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(1, store.pendingCount())
        assertEquals(1, store.listPending(operation.ownerId, 10, now).single().attemptCount)
        store.close()
    }

    @Test
    fun cancellationDuringSecondAttemptPersistenceReleasesFinalRetrySlot() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport(
            submitResult = {
                throw OperationTransportException("connection lost", retryable = true)
            },
            lookupResult = { null },
        )

        val cancelled = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now },
            maxAttempts = 2,
            shouldStop = {
                store.listPending(operation.ownerId, 10, now)
                    .singleOrNull()?.attemptCount == 2
            },
        ).runBatch()

        assertEquals(1, cancelled.deferred)
        assertEquals(1, cancelled.attempted)
        assertEquals(1, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(1, store.pendingCount())
        assertEquals(1, store.listPending(operation.ownerId, 10, now).single().attemptCount)

        val resumed = OutboxSyncWorker(
            store = store,
            transport = FakeTransport(
                submitResult = {
                    receipt(operation)
                },
                lookupResult = { null },
            ),
            ownerId = operation.ownerId,
            clock = { now + 2_000L },
            maxAttempts = 2,
        ).runBatch()
        assertEquals(1, resumed.acknowledged)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun cancellationDuringStatusLookupPreventsRetryButKnownReceiptIsStillApplied() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        var stopped = false
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("connection lost", retryable = true) },
            lookupResult = {
                stopped = true
                null
            },
        )

        val summary = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now },
            shouldStop = { stopped },
        ).runBatch()

        assertEquals(1, summary.deferred)
        assertEquals(1, summary.attempted)
        assertEquals(1, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun cancellationDuringStatusLookupDoesNotDiscardKnownDurableReceipt() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        var stopped = false
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("connection lost", retryable = true) },
            lookupResult = {
                stopped = true
                receipt(operation)
            },
        )

        val summary = OutboxSyncWorker(
            store = store,
            transport = transport,
            ownerId = operation.ownerId,
            clock = { now },
            shouldStop = { stopped },
        ).runBatch()

        assertEquals(1, summary.acknowledged)
        assertEquals(1, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun durableCoreRejectionMovesEntryToVisibleQuarantine() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("terminal conflict", httpStatus = 409) },
            lookupResult = {
                receipt(operation, status = "quarantined", committedAt = null, failureCode = "permission_revoked")
            },
        )

        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
        assertEquals(1, summary.quarantined)
        assertEquals(0, store.pendingCount())
        assertEquals("permission_revoked", store.listQuarantined(operation.ownerId).single().reason)
        assertEquals(1, transport.submissions)
        store.close()
    }

    @Test
    fun expiredUnknownOperationIsQuarantinedAndNeverReplayed() {
        val created = 1_700_000_000_000L
        val now = created + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS
        val store = store()
        val operation = operation(created)
        store.insert(operation, created + 1L)
        val transport = FakeTransport(lookupResult = { null })

        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
        assertEquals(0, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(1, summary.quarantined)
        assertEquals("retry_horizon_expired_unknown", store.listQuarantined(operation.ownerId).single().reason)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun protocolFailureIsNotRetriedAndOutboxEntryIsPreserved() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport(
            submitResult = { throw OperationTransportException("invalid local operation envelope") },
            lookupResult = { null },
        )

        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
        assertEquals(1, summary.deferred)
        assertEquals(1, transport.submissions)
        assertEquals(1, transport.lookups)
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun interruptedJobLeavesEveryUnacknowledgedOutboxRowDurable() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport()
        val thread = Thread.currentThread()
        thread.interrupt()
        try {
            val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
            assertEquals(1, summary.deferred)
            assertEquals(0, summary.attempted)
            assertEquals(0, transport.submissions)
            assertEquals(1, store.pendingCount())
        } finally {
            Thread.interrupted()
            store.close()
        }
    }

    @Test
    fun mismatchedDurableReceiptCannotAcknowledgeAnotherOperation() {
        val now = 1_700_000_000_100L
        val store = store()
        val operation = operation()
        store.insert(operation, now)
        val transport = FakeTransport(
            submitResult = {
                receipt(operation).copy(idempotencyKey = "different-idempotency-key")
            },
        )

        val summary = OutboxSyncWorker(store, transport, operation.ownerId, { now }).runBatch()
        assertEquals(1, summary.deferred)
        assertEquals(1, store.pendingCount())
        store.close()
    }

}
