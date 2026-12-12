package com.glafira.mobile.sync

/**
 * Bounded delivery coordinator for an Android background executor.
 *
 * The host schedules this runner off the UI thread (for example from the app's
 * lifecycle/work scheduler). One invocation processes a bounded FIFO batch,
 * persists attempts before sending, resolves uncertain outcomes by status lookup,
 * and never deletes a row on the basis of a transport response alone.
 */
class OutboxSyncWorker(
    private val store: OutboxStore,
    private val transport: OperationTransport,
    private val ownerId: String,
    private val clock: () -> Long = System::currentTimeMillis,
    private val maxAttempts: Int = DEFAULT_MAX_ATTEMPTS,
    private val shouldStop: () -> Boolean = { false },
) {
    init {
        require(ownerId.isNotBlank()) { "ownerId must not be blank" }
        require(maxAttempts in 1..MAX_ALLOWED_ATTEMPTS) { "maxAttempts is outside the safe bound" }
    }

    fun runBatch(limit: Int = OutboxStore.DEFAULT_BATCH_SIZE): OutboxSyncSummary {
        val now = clock()
        val pending = store.listPending(ownerId, limit, now)
        val expired = store.listExpiredForReconciliation(ownerId, limit, now)
        var acknowledged = 0
        var quarantined = 0
        var deferred = 0
        var attempted = 0

        for ((index, entry) in pending.withIndex()) {
            if (isStopped()) {
                deferred += pending.size - index
                break
            }
            val outcome = try {
                deliver(entry, now)
            } catch (_: Exception) {
                EntryOutcome(deferred = 1)
            }
            attempted += outcome.attempted
            acknowledged += outcome.acknowledged
            quarantined += outcome.quarantined
            deferred += outcome.deferred
        }
        if (isStopped()) {
            deferred += expired.size
        } else for ((index, entry) in expired.withIndex()) {
            if (isStopped()) {
                deferred += expired.size - index
                break
            }
            val outcome = try {
                reconcileExpired(entry)
            } catch (_: Exception) {
                EntryOutcome(deferred = 1)
            }
            acknowledged += outcome.acknowledged
            quarantined += outcome.quarantined
            deferred += outcome.deferred
        }
        return OutboxSyncSummary(
            examined = pending.size + expired.size,
            attempted = attempted,
            acknowledged = acknowledged,
            quarantined = quarantined,
            deferred = deferred,
        )
    }

    private fun isStopped(): Boolean = Thread.currentThread().isInterrupted || shouldStop()

    private fun deliver(entry: PendingOutboxEntry, now: Long): EntryOutcome {
        val operation = entry.operation
        // A previous execution may have stopped after an uncertain POST. Resolve
        // that outcome before any later execution is allowed to submit again.
        if (entry.attemptCount > 0) {
            val known = try {
                transport.lookup(operation)
            } catch (_: Exception) {
                return EntryOutcome(deferred = 1)
            }
            if (known != null && known.status != "pending") return applyReceipt(operation, known)
            if (isStopped()) return EntryOutcome(deferred = 1)
        }
        val retryNow = clock()
        if (retryNow >= operation.expiresAtEpochMillis) {
            return reconcileExpired(entry)
        }
        if (entry.attemptCount >= maxAttempts ||
            !backoffElapsed(entry.lastAttemptAtEpochMillis, entry.attemptCount, retryNow)
        ) {
            return EntryOutcome(deferred = 1)
        }

        val firstAttempt = try {
            store.recordAttempt(operation.operationId, retryNow)
        } catch (_: Exception) {
            // No network write is allowed until the attempt is durably recorded.
            return reconcile(entry)
        }
        val firstFailure = try {
            return applyReceipt(operation, transport.submit(operation), attempted = 1)
        } catch (error: Exception) {
            error
        }

        // A stopped execution must not continue network reconciliation or retry
        // after an uncertain POST. The durable row remains for the next execution.
        if (isStopped()) return EntryOutcome(deferred = 1, attempted = 1)

        // A POST may have committed before the connection failed. Ask Core for its
        // durable receipt before deciding whether another POST is safe.
        val known = try {
            transport.lookup(operation)
        } catch (_: Exception) {
            return EntryOutcome(deferred = 1, attempted = 1)
        }
        // A receipt already obtained is authoritative and may still be applied
        // locally after cancellation. An absent receipt must never trigger a retry
        // once this execution has been stopped.
        if (known != null) return applyReceipt(operation, known, attempted = 1)
        if (isStopped()) return EntryOutcome(deferred = 1, attempted = 1)

        if (!isRetryableTransportFailure(firstFailure) || entry.attemptCount + 1 >= maxAttempts) {
            return EntryOutcome(deferred = 1, attempted = 1)
        }
        val retryAt = clock()
        if (retryAt >= operation.expiresAtEpochMillis) {
            return reconcileExpired(entry).copy(attempted = 1)
        }

        if (isStopped()) return EntryOutcome(deferred = 1, attempted = 1)
        return try {
            val retryAttempt = store.recordAttemptIfActive(
                operation.operationId,
                retryAt,
                shouldContinue = { !isStopped() },
            ) ?: return EntryOutcome(deferred = 1, attempted = 1)
            // Cancellation can also arrive just after the transaction commits.
            if (isStopped()) {
                store.rollbackUnstartedAttempt(
                    operationId = operation.operationId,
                    recorded = retryAttempt,
                    previousAttemptCount = firstAttempt.attemptCount,
                    previousLastAttemptAtEpochMillis = firstAttempt.lastAttemptAtEpochMillis,
                )
                return EntryOutcome(deferred = 1, attempted = 1)
            }
            try {
                applyReceipt(operation, transport.submit(operation), attempted = 2)
            } catch (_: Exception) {
                // The second outcome is also uncertain: lookup only, never a third POST.
                val finalReceipt = transport.lookup(operation)
                if (finalReceipt == null) EntryOutcome(deferred = 1, attempted = 2)
                else applyReceipt(operation, finalReceipt, attempted = 2)
            }
        } catch (_: Exception) {
            EntryOutcome(deferred = 1, attempted = 1)
        }
    }

    private fun reconcileExpired(entry: PendingOutboxEntry): EntryOutcome {
        val receipt = try {
            transport.lookup(entry.operation)
        } catch (_: Exception) {
            return EntryOutcome(deferred = 1)
        }
        if (receipt == null) {
            // It is no longer safe to replay an operation beyond its retry horizon.
            val moved = store.quarantine(
                entry.operation.operationId,
                "retry_horizon_expired_unknown",
                clock(),
            )
            return if (moved) EntryOutcome(quarantined = 1) else EntryOutcome(deferred = 1)
        }
        return applyReceipt(entry.operation, receipt)
    }

    private fun reconcile(entry: PendingOutboxEntry): EntryOutcome {
        val receipt = try {
            transport.lookup(entry.operation)
        } catch (_: Exception) {
            return EntryOutcome(deferred = 1)
        }
        return if (receipt == null) EntryOutcome(deferred = 1)
        else applyReceipt(entry.operation, receipt)
    }

    private fun applyReceipt(
        operation: OutboxOperation,
        receipt: OperationReceipt,
        attempted: Int = 0,
    ): EntryOutcome {
        if (receipt.operationId != operation.operationId ||
            receipt.idempotencyKey != operation.idempotencyKey
        ) {
            return EntryOutcome(deferred = 1, attempted = attempted)
        }
        val expectedFingerprint = operation.coreRequestFingerprintSha256()
            ?: return EntryOutcome(deferred = 1, attempted = attempted)
        if (receipt.requestFingerprintSha256 != expectedFingerprint) {
            return EntryOutcome(deferred = 1, attempted = attempted)
        }
        return when (receipt.status) {
            "applied" -> {
                if (receipt.committedAt.isNullOrBlank()) {
                    EntryOutcome(deferred = 1, attempted = attempted)
                } else {
                    val acknowledgement = VerifiedDurableAcknowledgement.afterVerification(
                        operationId = operation.operationId,
                        idempotencyKey = operation.idempotencyKey,
                        fingerprintSha256 = OutboxStore.envelopeFingerprintSha256(operation),
                        receiptId = "${operation.operationId}:${receipt.committedAt}",
                        verifiedAtEpochMillis = clock(),
                    )
                    if (store.acknowledge(acknowledgement)) {
                        EntryOutcome(acknowledged = 1, attempted = attempted)
                    } else {
                        EntryOutcome(deferred = 1, attempted = attempted)
                    }
                }
            }
            "quarantined", "expired" -> {
                val reason = when (receipt.status) {
                    "expired" -> "retry_horizon_expired"
                    else -> receipt.failureCode
                        ?.takeIf { SAFE_REASON.matches(it) }
                        ?: "core_rejected"
                }
                if (store.quarantine(operation.operationId, reason, clock())) {
                    EntryOutcome(quarantined = 1, attempted = attempted)
                } else {
                    EntryOutcome(deferred = 1, attempted = attempted)
                }
            }
            "pending" -> EntryOutcome(deferred = 1, attempted = attempted)
            else -> EntryOutcome(deferred = 1, attempted = attempted)
        }
    }

    private fun isRetryableTransportFailure(error: Exception): Boolean {
        val transportError = error as? OperationTransportException ?: return false
        val status = transportError.httpStatus
        return transportError.retryable || status == 408 || (status != null && status >= 500)
    }

    private fun backoffElapsed(lastAttempt: Long?, attempts: Int, now: Long): Boolean {
        if (lastAttempt == null || attempts == 0) return true
        val exponent = (attempts - 1).coerceIn(0, MAX_BACKOFF_EXPONENT)
        val delay = (INITIAL_BACKOFF_MILLIS shl exponent).coerceAtMost(MAX_BACKOFF_MILLIS)
        return now >= lastAttempt && now - lastAttempt >= delay
    }

    private data class EntryOutcome(
        val acknowledged: Int = 0,
        val quarantined: Int = 0,
        val deferred: Int = 0,
        val attempted: Int = 0,
    )

    companion object {
        const val DEFAULT_MAX_ATTEMPTS = 8
        const val MAX_ALLOWED_ATTEMPTS = 12
        private const val INITIAL_BACKOFF_MILLIS = 2_000L
        private const val MAX_BACKOFF_MILLIS = 60L * 60L * 1000L
        private const val MAX_BACKOFF_EXPONENT = 11
        private val SAFE_REASON = Regex("^[a-z][a-z0-9_]{0,63}$")
    }
}

data class OutboxSyncSummary(
    val examined: Int,
    val attempted: Int,
    val acknowledged: Int,
    val quarantined: Int,
    val deferred: Int,
)
