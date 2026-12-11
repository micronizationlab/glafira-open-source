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
) {
    init {
        require(ownerId.isNotBlank()) { "ownerId must not be blank" }
        require(maxAttempts in 1..MAX_ALLOWED_ATTEMPTS) { "maxAttempts is outside the safe bound" }
    }

    fun runBatch(
        limit: Int = OutboxStore.DEFAULT_BATCH_SIZE,
        shouldStop: () -> Boolean = { false },
    ): OutboxSyncSummary {
        val now = clock()
        val pending = store.listPending(ownerId, limit, now)
        val expired = store.listExpiredForReconciliation(ownerId, limit, now)
        val batch = (pending.map { BatchItem(it, expired = false) } +
            expired.map { BatchItem(it, expired = true) })
            .sortedWith(
                compareBy<BatchItem> { it.entry.operation.createdAtEpochMillis }
                    .thenBy { it.entry.operation.operationId }
            )
            .take(limit)

        var acknowledged = 0
        var quarantined = 0
        var deferred = 0
        var attempted = 0
        var examined = 0

        for ((index, item) in batch.withIndex()) {
            if (shouldStop()) {
                deferred += batch.size - index
                transport.cancel()
                break
            }
            val outcome = try {
                if (item.expired) reconcileExpired(item.entry, shouldStop)
                else deliver(item.entry, now, shouldStop)
            } catch (error: Exception) {
                if (isAuthoritativeSessionFailure(error)) throw error
                EntryOutcome(deferred = 1)
            }
            examined += 1
            attempted += outcome.attempted
            acknowledged += outcome.acknowledged
            quarantined += outcome.quarantined
            deferred += outcome.deferred
        }

        // More rows than fit in this invocation require another bounded job run.
        if (store.pendingCount(ownerId) > 0 && deferred == 0) deferred = 1
        return OutboxSyncSummary(
            examined = examined,
            attempted = attempted,
            acknowledged = acknowledged,
            quarantined = quarantined,
            deferred = deferred,
        )
    }

    private data class BatchItem(
        val entry: PendingOutboxEntry,
        val expired: Boolean,
    )

    private fun deliver(
        entry: PendingOutboxEntry,
        now: Long,
        shouldStop: () -> Boolean,
    ): EntryOutcome {
        val operation = entry.operation
        if (shouldStop()) return EntryOutcome(deferred = 1)
        if (entry.attemptCount >= maxAttempts ||
            !backoffElapsed(entry.lastAttemptAtEpochMillis, entry.attemptCount, now)
        ) {
            return reconcile(entry, shouldStop)
        }

        try {
            store.recordAttempt(operation.operationId, now)
        } catch (_: Exception) {
            // No network write is allowed until the attempt is durably recorded.
            return reconcile(entry)
        }
        if (shouldStop()) return EntryOutcome(deferred = 1, attempted = 1)
        val firstFailure = try {
            return applyReceipt(operation, transport.submit(operation), attempted = 1)
        } catch (error: Exception) {
            if (isAuthoritativeSessionFailure(error)) throw error
            error
        }

        // A POST may have committed before the connection failed. Always ask Core
        // for its durable receipt before deciding whether another POST is safe.
        if (shouldStop()) return EntryOutcome(deferred = 1, attempted = 1)
        val known = try {
            transport.lookup(operation)
        } catch (error: Exception) {
            if (isAuthoritativeSessionFailure(error)) throw error
            return EntryOutcome(deferred = 1, attempted = 1)
        }
        if (known != null) return applyReceipt(operation, known, attempted = 1)

        if (!isRetryableTransportFailure(firstFailure) || entry.attemptCount + 1 >= maxAttempts) {
            return EntryOutcome(deferred = 1, attempted = 1)
        }
        val retryAt = clock()
        if (retryAt >= operation.expiresAtEpochMillis) {
            return EntryOutcome(deferred = 1, attempted = 1)
        }

        if (shouldStop()) return EntryOutcome(deferred = 1, attempted = 1)
        return try {
            store.recordAttempt(operation.operationId, retryAt)
            if (shouldStop()) return EntryOutcome(deferred = 1, attempted = 1)
            try {
                applyReceipt(operation, transport.submit(operation), attempted = 2)
            } catch (error: Exception) {
                if (isAuthoritativeSessionFailure(error)) throw error
                // The second outcome is also uncertain: lookup only, never a third POST.
                if (shouldStop()) return EntryOutcome(deferred = 1, attempted = 2)
                val finalReceipt = try {
                    transport.lookup(operation)
                } catch (lookupError: Exception) {
                    if (isAuthoritativeSessionFailure(lookupError)) throw lookupError
                    return EntryOutcome(deferred = 1, attempted = 2)
                }
                if (finalReceipt == null) EntryOutcome(deferred = 1, attempted = 2)
                else applyReceipt(operation, finalReceipt, attempted = 2)
            }
        } catch (error: Exception) {
            if (isAuthoritativeSessionFailure(error)) throw error
            EntryOutcome(deferred = 1, attempted = 1)
        }
    }

    private fun reconcileExpired(
        entry: PendingOutboxEntry,
        shouldStop: () -> Boolean,
    ): EntryOutcome {
        if (shouldStop()) return EntryOutcome(deferred = 1)
        val receipt = try {
            transport.lookup(entry.operation)
        } catch (error: Exception) {
            if (isAuthoritativeSessionFailure(error)) throw error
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

    private fun reconcile(entry: PendingOutboxEntry, shouldStop: () -> Boolean): EntryOutcome {
        if (shouldStop()) return EntryOutcome(deferred = 1)
        val receipt = try {
            transport.lookup(entry.operation)
        } catch (error: Exception) {
            if (isAuthoritativeSessionFailure(error)) throw error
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

    private fun isAuthoritativeSessionFailure(error: Exception): Boolean {
        val transportError = error as? OperationTransportException ?: return false
        return transportError.httpStatus == 401 ||
            transportError.httpStatus == 403 ||
            transportError.pairingChanged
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
