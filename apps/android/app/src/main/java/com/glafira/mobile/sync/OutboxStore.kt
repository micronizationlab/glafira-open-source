package com.glafira.mobile.sync

import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.database.DatabaseErrorHandler
import android.database.SQLException
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import org.json.JSONObject
import java.io.Closeable
import java.nio.charset.StandardCharsets
import java.security.MessageDigest

/**
 * A locally durable, bounded FIFO store for immutable Android operation envelopes.
 *
 * Rows are retained until a caller supplies a VerifiedDurableAcknowledgement.
 * Expired rows are exposed separately for reconciliation and are never returned
 * by [listPending], so an uncertain expired operation is not automatically replayed.
 */
class OutboxStore(
    context: Context,
    private val budget: OutboxBudget = OutboxBudget(),
    databaseName: String = DEFAULT_DATABASE_NAME,
) : Closeable {
    private val helper: OutboxDatabaseHelper

    init {
        require(databaseName.isNotBlank() && '/' !in databaseName && '\\' !in databaseName) {
            "databaseName must be a non-empty file name"
        }
        helper = OutboxDatabaseHelper(context.applicationContext, databaseName)
    }

    /**
     * Inserts an immutable operation. Returns false for an exact idempotent duplicate.
     * Reusing either unique identity with different content always fails.
     */
    fun insert(
        operation: OutboxOperation,
        nowEpochMillis: Long = System.currentTimeMillis(),
    ): Boolean {
        require(nowEpochMillis > 0L) { "nowEpochMillis must be positive" }
        require(operation.expiresAtEpochMillis > nowEpochMillis) {
            "already-expired operations cannot enter the outbox"
        }
        require(operation.isCoreLiteJournalCompatible) {
            "operation payload exceeds the Core Lite 64 KiB journal limit"
        }
        val serialized = serializeEnvelope(operation)
        val serializedSize = serialized.size.toLong()
        val fingerprint = sha256(serialized)
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            database.delete(
                IDENTITY_HISTORY_TABLE,
                "expires_at_epoch_millis <= ? AND NOT EXISTS (" +
                    "SELECT 1 FROM $TABLE WHERE $TABLE.operation_id = $IDENTITY_HISTORY_TABLE.operation_id)",
                arrayOf(nowEpochMillis.toString()),
            )
            val byOperationId = findIdentity(database, "operation_id", operation.operationId)
            val byIdempotencyKey = findIdentity(database, "idempotency_key", operation.idempotencyKey)

            if (byOperationId != null || byIdempotencyKey != null) {
                if (byOperationId == null || byIdempotencyKey == null ||
                    byOperationId.operationId != byIdempotencyKey.operationId
                ) {
                    throw OutboxConflictException("operation ID or idempotency key is already assigned")
                }
                if (byOperationId.fingerprintSha256 != fingerprint) {
                    throw OutboxConflictException("operation identity was reused with different content")
                }
                database.setTransactionSuccessful()
                return false
            }

            val currentUsage = currentSerializedUsage(database)
            if (!budget.canAdmit(currentUsage, serializedSize)) {
                throw OutboxFullException(
                    "outbox budget exceeded: remaining=" + budget.remainingBytes(currentUsage) + ", required=" + serializedSize
                )
            }

            val history = ContentValues().apply {
                put("operation_id", operation.operationId)
                put("idempotency_key", operation.idempotencyKey)
                put("fingerprint_sha256", fingerprint)
                put("expires_at_epoch_millis", operation.createdAtEpochMillis + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS)
            }
            database.insertOrThrow(IDENTITY_HISTORY_TABLE, null, history)
            database.insertOrThrow(TABLE, null, operationValues(operation, serializedSize, fingerprint))
            database.setTransactionSuccessful()
            return true
        } finally {
            database.endTransaction()
        }
    }

    /**
     * Returns a bounded FIFO batch of unexpired pending operations without mutating rows.
     */
    fun listPending(
        ownerId: String,
        limit: Int = DEFAULT_BATCH_SIZE,
        nowEpochMillis: Long = System.currentTimeMillis(),
    ): List<PendingOutboxEntry> {
        requireIdentifier("ownerId", ownerId)
        requireValidBatch(limit)
        require(nowEpochMillis > 0L) { "nowEpochMillis must be positive" }
        return queryEntries(
            selection = "owner_id = ? AND expires_at_epoch_millis > ?",
            selectionArgs = arrayOf(ownerId, nowEpochMillis.toString()),
            limit = limit,
        )
    }

    /**
     * Returns expired, unacknowledged operations for status reconciliation only.
     * These entries must not be automatically replayed as new effects.
     */
    fun listExpiredForReconciliation(
        ownerId: String,
        limit: Int = DEFAULT_BATCH_SIZE,
        nowEpochMillis: Long = System.currentTimeMillis(),
    ): List<PendingOutboxEntry> {
        requireIdentifier("ownerId", ownerId)
        requireValidBatch(limit)
        require(nowEpochMillis > 0L) { "nowEpochMillis must be positive" }
        return queryEntries(
            selection = "owner_id = ? AND expires_at_epoch_millis <= ?",
            selectionArgs = arrayOf(ownerId, nowEpochMillis.toString()),
            limit = limit,
        )
    }

    /**
     * Persists one retry attempt before transport begins. The same operation identity,
     * payload bytes and payload hash remain unchanged across attempts.
     */
    fun recordAttempt(
        operationId: String,
        attemptedAtEpochMillis: Long = System.currentTimeMillis(),
    ): RetryMetadata =
        recordAttemptIfActive(operationId, attemptedAtEpochMillis) { true }
            ?: error("unconditional outbox attempt was unexpectedly cancelled")

    /**
     * Persists an attempt only if the worker is still active immediately before
     * the transaction commits. Returning null rolls back the reservation, so a
     * cancellation observed during SQLite persistence cannot consume a retry slot.
     */
    fun recordAttemptIfActive(
        operationId: String,
        attemptedAtEpochMillis: Long = System.currentTimeMillis(),
        shouldContinue: () -> Boolean,
    ): RetryMetadata? {
        requireIdentifier("operationId", operationId)
        require(attemptedAtEpochMillis > 0L) { "attemptedAtEpochMillis must be positive" }
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val row = database.rawQuery(
                "SELECT attempt_count, expires_at_epoch_millis FROM $TABLE WHERE operation_id = ?",
                arrayOf(operationId),
            ).use { cursor ->
                if (!cursor.moveToFirst()) null
                else cursor.getInt(0) to cursor.getLong(1)
            } ?: throw OutboxOperationNotFoundException(operationId)

            if (attemptedAtEpochMillis >= row.second) {
                throw OutboxOperationExpiredException("expired operation must be reconciled, not replayed")
            }
            if (row.first == Int.MAX_VALUE) {
                throw IllegalStateException("outbox attempt counter is exhausted")
            }
            val nextCount = row.first + 1
            val values = ContentValues().apply {
                put("attempt_count", nextCount)
                put("last_attempt_at_epoch_millis", attemptedAtEpochMillis)
            }
            val updated = database.update(
                TABLE,
                values,
                "operation_id = ? AND attempt_count = ?",
                arrayOf(operationId, row.first.toString()),
            )
            check(updated == 1) { "outbox attempt metadata changed unexpectedly" }
            if (!shouldContinue()) return null
            database.setTransactionSuccessful()
            return RetryMetadata(nextCount, attemptedAtEpochMillis)
        } finally {
            database.endTransaction()
        }
    }

    /**
     * Releases a retry slot if cancellation is observed after persistence but
     * before the corresponding network request starts. A compare-and-set check
     * prevents cleanup from overwriting newer retry metadata.
     */
    fun rollbackUnstartedAttempt(
        operationId: String,
        recorded: RetryMetadata,
        previousAttemptCount: Int,
        previousLastAttemptAtEpochMillis: Long?,
    ): Boolean {
        requireIdentifier("operationId", operationId)
        require(previousAttemptCount >= 0) { "previousAttemptCount must not be negative" }
        require(recorded.attemptCount == previousAttemptCount + 1) {
            "recorded attempt must immediately follow previous attempt"
        }
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val values = ContentValues().apply {
                put("attempt_count", previousAttemptCount)
                if (previousLastAttemptAtEpochMillis == null) putNull("last_attempt_at_epoch_millis")
                else put("last_attempt_at_epoch_millis", previousLastAttemptAtEpochMillis)
            }
            val updated = database.update(
                TABLE,
                values,
                "operation_id = ? AND attempt_count = ? AND last_attempt_at_epoch_millis = ?",
                arrayOf(
                    operationId,
                    recorded.attemptCount.toString(),
                    recorded.lastAttemptAtEpochMillis.toString(),
                ),
            )
            if (updated != 1) return false
            database.setTransactionSuccessful()
            return true
        } finally {
            database.endTransaction()
        }
    }

    /**
     * Deletes exactly the row named by a verified durable receipt. Unknown or mismatched
     * acknowledgements return false and leave every row untouched.
     */
    fun acknowledge(acknowledgement: VerifiedDurableAcknowledgement): Boolean {
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val deleted = database.delete(
                TABLE,
                "operation_id = ? AND idempotency_key = ? AND fingerprint_sha256 = ?",
                arrayOf(
                    acknowledgement.operationId,
                    acknowledgement.idempotencyKey,
                    acknowledgement.fingerprintSha256,
                ),
            )
            database.setTransactionSuccessful()
            return deleted == 1
        } finally {
            database.endTransaction()
        }
    }

    /**
     * Atomically moves a terminally rejected operation into durable, owner-visible
     * quarantine before releasing active outbox capacity. Identity history is retained.
     */
    fun quarantine(
        operationId: String,
        reason: String,
        quarantinedAtEpochMillis: Long = System.currentTimeMillis(),
    ): Boolean {
        requireIdentifier("operationId", operationId)
        require(reason.matches(Regex("^[a-z][a-z0-9_]{0,63}$"))) {
            "quarantine reason must be a safe diagnostic code"
        }
        require(quarantinedAtEpochMillis > 0L) { "quarantinedAtEpochMillis must be positive" }
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val exists = database.rawQuery(
                "SELECT 1 FROM $TABLE WHERE operation_id = ?",
                arrayOf(operationId),
            ).use { it.moveToFirst() }
            if (!exists) {
                database.setTransactionSuccessful()
                return false
            }
            database.execSQL(
                "INSERT INTO $QUARANTINE_TABLE SELECT *, ?, ? FROM $TABLE WHERE operation_id = ?",
                arrayOf<Any?>(reason, quarantinedAtEpochMillis, operationId),
            )
            val deleted = database.delete(TABLE, "operation_id = ?", arrayOf(operationId))
            check(deleted == 1) { "outbox row changed during quarantine transaction" }
            database.setTransactionSuccessful()
            return true
        } finally {
            database.endTransaction()
        }
    }

    /** Returns durable quarantined entries for owner-visible reconciliation. */
    fun listQuarantined(ownerId: String, limit: Int = DEFAULT_BATCH_SIZE): List<QuarantinedOutboxEntry> {
        requireIdentifier("ownerId", ownerId)
        requireValidBatch(limit)
        val result = ArrayList<QuarantinedOutboxEntry>(limit)
        helper.readableDatabase.query(
            QUARANTINE_TABLE,
            null,
            "owner_id = ?",
            arrayOf(ownerId),
            null,
            null,
            "quarantined_at_epoch_millis ASC, operation_id ASC",
            limit.toString(),
        ).use { cursor ->
            while (cursor.moveToNext()) {
                result += QuarantinedOutboxEntry(
                    entry = readEntry(cursor),
                    reason = cursor.string("quarantine_reason"),
                    quarantinedAtEpochMillis = cursor.getLong(
                        cursor.getColumnIndexOrThrow("quarantined_at_epoch_millis"),
                    ),
                )
            }
        }
        return result
    }

    /** Current durable server cursor, committed atomically with the local entity cache. */
    fun syncCursor(): Long = helper.readableDatabase.rawQuery(
        "SELECT cursor FROM sync_metadata WHERE singleton_id = 1",
        null,
    ).use { cursor ->
        check(cursor.moveToFirst()) { "sync cursor metadata is missing" }
        cursor.getLong(0)
    }

    /**
     * Applies an incremental authoritative batch and advances its cursor in one
     * SQLite transaction. Tombstones dominate older entity updates.
     */
    fun applyIncrementalSyncBatch(batch: IncrementalSyncBatch) {
        require(batch.nextCursor >= 0L) { "nextCursor must be non-negative" }
        batch.entities.forEach { validateEntitySnapshot(it) }
        batch.tombstones.forEach { validateTombstone(it) }
        val identities = HashSet<String>()
        batch.entities.forEach { require(identities.add("${it.domain}:${it.aggregateId}")) { "duplicate entity in sync batch" } }
        batch.tombstones.forEach { require(identities.add("${it.domain}:${it.aggregateId}")) { "entity and tombstone overlap in sync batch" } }

        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val current = readSyncCursor(database)
            require(batch.nextCursor >= current) { "sync cursor cannot move backwards" }
            batch.entities.forEach { entity ->
                require(entity.syncSequence > current && entity.syncSequence <= batch.nextCursor) {
                    "entity sequence is outside the incremental cursor window"
                }
                val tombstoneSequence = readSequence(database, TOMBSTONE_CACHE_TABLE, entity.domain, entity.aggregateId)
                if (tombstoneSequence != null && tombstoneSequence >= entity.syncSequence) return@forEach
                database.delete(
                    TOMBSTONE_CACHE_TABLE,
                    "domain = ? AND aggregate_id = ?",
                    arrayOf(entity.domain, entity.aggregateId),
                )
                val existingSequence = readSequence(database, ENTITY_CACHE_TABLE, entity.domain, entity.aggregateId)
                if (existingSequence == null || existingSequence <= entity.syncSequence) {
                    writeEntity(database, entity)
                }
            }
            batch.tombstones.forEach { tombstone ->
                require(tombstone.syncSequence > current && tombstone.syncSequence <= batch.nextCursor) {
                    "tombstone sequence is outside the incremental cursor window"
                }
                val entitySequence = readSequence(database, ENTITY_CACHE_TABLE, tombstone.domain, tombstone.aggregateId)
                if (entitySequence != null && entitySequence > tombstone.syncSequence) return@forEach
                database.delete(
                    ENTITY_CACHE_TABLE,
                    "domain = ? AND aggregate_id = ?",
                    arrayOf(tombstone.domain, tombstone.aggregateId),
                )
                val existingSequence = readSequence(database, TOMBSTONE_CACHE_TABLE, tombstone.domain, tombstone.aggregateId)
                if (existingSequence == null || existingSequence <= tombstone.syncSequence) {
                    writeTombstone(database, tombstone)
                }
            }
            writeSyncCursor(database, batch.nextCursor)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    /**
     * Replaces the complete authoritative cache and cursor atomically. No stale
     * entity or tombstone from the previous snapshot can survive a successful commit.
     */
    fun applyFullSyncSnapshot(snapshot: FullSyncSnapshot) {
        require(snapshot.cursor >= 0L) { "snapshot cursor must be non-negative" }
        snapshot.entities.forEach { validateEntitySnapshot(it) }
        snapshot.tombstones.forEach { validateTombstone(it) }
        val identities = HashSet<String>()
        snapshot.entities.forEach {
            require(it.syncSequence <= snapshot.cursor) { "snapshot entity is newer than its cursor" }
            require(identities.add("${it.domain}:${it.aggregateId}")) { "duplicate entity in full snapshot" }
        }
        snapshot.tombstones.forEach {
            require(it.syncSequence <= snapshot.cursor) { "snapshot tombstone is newer than its cursor" }
            require(identities.add("${it.domain}:${it.aggregateId}")) { "entity and tombstone overlap in full snapshot" }
        }

        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val currentCursor = readSyncCursor(database)
            require(snapshot.cursor >= currentCursor) {
                "full sync snapshot cursor cannot move backwards"
            }
            database.delete(ENTITY_CACHE_TABLE, null, null)
            database.delete(TOMBSTONE_CACHE_TABLE, null, null)
            snapshot.entities.forEach { writeEntity(database, it) }
            snapshot.tombstones.forEach { writeTombstone(database, it) }
            writeSyncCursor(database, snapshot.cursor)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    /** Opaque, domain-bound cursor returned by Core Lite; never decoded by Android. */
    /**
     * Bind the shared-data cache to the current saved Bridge pairing. A changed or
     * previously-unbound pairing clears only shared cache/sync state, never outbox work.
     */
    fun ensureSharedCacheBinding(binding: String): Boolean {
        require(binding.isNotBlank() && binding.length <= 2048) { "Bridge pairing identity is invalid" }
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            val current = database.rawQuery(
                "SELECT binding FROM $SHARED_CACHE_BINDING_TABLE WHERE singleton_id = 1",
                null,
            ).use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
            if (current == binding) {
                database.setTransactionSuccessful()
                return false
            }
            run {
                database.delete(ENTITY_CACHE_TABLE, null, null)
                database.delete(TOMBSTONE_CACHE_TABLE, null, null)
                database.delete(OPAQUE_SYNC_METADATA_TABLE, null, null)
                database.delete(SYNC_METADATA_TABLE, null, null)
                val legacyCursor = ContentValues().apply {
                    put("singleton_id", 1)
                    put("cursor", 0L)
                }
                database.insertOrThrow(SYNC_METADATA_TABLE, null, legacyCursor)
                clearPagedSnapshot(database)
                val values = ContentValues().apply {
                    put("singleton_id", 1)
                    put("binding", binding)
                }
                check(
                    database.insertWithOnConflict(
                        SHARED_CACHE_BINDING_TABLE, null, values, SQLiteDatabase.CONFLICT_REPLACE,
                    ) != -1L,
                ) { "unable to persist Bridge pairing identity" }
            }
            database.setTransactionSuccessful()
            return true
        } finally {
            database.endTransaction()
        }
    }

    /** Clear shared data when a pairing is removed or cannot be identified. */
    fun clearSharedCacheBinding() {
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            database.delete(ENTITY_CACHE_TABLE, null, null)
            database.delete(TOMBSTONE_CACHE_TABLE, null, null)
            database.delete(OPAQUE_SYNC_METADATA_TABLE, null, null)
            database.delete(SYNC_METADATA_TABLE, null, null)
            database.delete(SHARED_CACHE_BINDING_TABLE, null, null)
            database.insertOrThrow(
                SYNC_METADATA_TABLE,
                null,
                ContentValues().apply {
                    put("singleton_id", 1)
                    put("cursor", 0L)
                },
            )
            clearPagedSnapshot(database)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    fun domainSyncState(domain: String): OpaqueDomainSyncState? {
        require(domain == "projects" || domain == "tasks") { "unsupported shared sync domain" }
        return readOpaqueSyncState(helper.readableDatabase, domain)
    }

    /**
     * Apply one server page and its opaque cursor in the same SQLite transaction.
     * Numeric sequences are used only for local idempotency/tombstone ordering.
     */
    fun applyOpaqueIncrementalPage(
        domain: String,
        nextCursor: String,
        windowWatermark: Long,
        complete: Boolean,
        entities: List<SharedEntitySnapshot>,
        tombstones: List<SharedEntityTombstone>,
        expectedPairingBinding: String? = null,
    ) {
        require(domain == "projects" || domain == "tasks") { "unsupported shared sync domain" }
        require(OPAQUE_CURSOR_PATTERN.matches(nextCursor)) { "nextCursor is not a valid opaque token" }
        require(windowWatermark >= 0L) { "windowWatermark must be non-negative" }
        require(entities.all { it.domain == domain }) { "incremental page contains an entity from another domain" }
        require(tombstones.all { it.domain == domain }) { "incremental page contains a tombstone from another domain" }
        entities.forEach(::validateOpaqueEntitySnapshot)
        tombstones.forEach(::validateTombstone)
        require(entities.size + tombstones.size <= MAX_INCREMENTAL_PAGE_ITEMS) {
            "incremental page exceeds its bounded record count"
        }
        val events = (entities.map { it.syncSequence to (it as Any) } +
            tombstones.map { it.syncSequence to (it as Any) }).sortedBy { it.first }
        require(events.zipWithNext().all { (previous, next) -> previous.first < next.first }) {
            "incremental page contains duplicate or unordered server sequences"
        }
        require(events.all { it.first <= windowWatermark }) {
            "incremental page item is newer than its server window watermark"
        }

        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            requireSharedCacheBinding(database, expectedPairingBinding)
            val current = readOpaqueSyncState(database, domain)
                ?: throw IllegalStateException("full snapshot is required before incremental sync")
            require(windowWatermark >= current.appliedSequence) {
                "server window watermark cannot move backwards"
            }
            events.forEach { (sequence, event) ->
                if (sequence <= current.appliedSequence) return@forEach
                when (event) {
                    is SharedEntitySnapshot -> {
                        val tombstoneSequence = readSequence(
                            database, TOMBSTONE_CACHE_TABLE, event.domain, event.aggregateId,
                        )
                        if (tombstoneSequence != null && tombstoneSequence >= sequence) return@forEach
                        database.delete(
                            TOMBSTONE_CACHE_TABLE,
                            "domain = ? AND aggregate_id = ?",
                            arrayOf(event.domain, event.aggregateId),
                        )
                        val existingSequence = readSequence(
                            database, ENTITY_CACHE_TABLE, event.domain, event.aggregateId,
                        )
                        if (existingSequence == null || existingSequence <= sequence) {
                            writeEntity(database, event)
                        }
                    }
                    is SharedEntityTombstone -> {
                        val entitySequence = readSequence(
                            database, ENTITY_CACHE_TABLE, event.domain, event.aggregateId,
                        )
                        if (entitySequence != null && entitySequence > sequence) return@forEach
                        database.delete(
                            ENTITY_CACHE_TABLE,
                            "domain = ? AND aggregate_id = ?",
                            arrayOf(event.domain, event.aggregateId),
                        )
                        val existingSequence = readSequence(
                            database, TOMBSTONE_CACHE_TABLE, event.domain, event.aggregateId,
                        )
                        if (existingSequence == null || existingSequence <= sequence) {
                            writeTombstone(database, event)
                        }
                    }
                }
            }
            val pageSequence = maxOf(
                current.appliedSequence,
                events.lastOrNull()?.first ?: current.appliedSequence,
            )
            val appliedSequence = if (complete) windowWatermark else pageSequence
            writeOpaqueSyncState(database, domain, nextCursor, appliedSequence)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    /** Persist the first page of a full snapshot while keeping partial data invisible. */
    fun beginPagedSnapshot(
        snapshotId: String,
        expiresAt: String,
        watermarkSequence: Long,
        retainedFloorSequence: Long,
        feedGeneration: String,
        projectsCursor: String,
        tasksCursor: String,
        nextCursor: String?,
        complete: Boolean,
        entities: List<SharedEntitySnapshot>,
        tombstones: List<SharedEntityTombstone>,
        expectedPairingBinding: String? = null,
    ) {
        require(SNAPSHOT_ID_PATTERN.matches(snapshotId)) { "snapshotId is invalid" }
        require(expiresAt.isNotBlank()) { "snapshot expiry is required" }
        require(
            watermarkSequence >= 0L &&
                retainedFloorSequence >= 1L &&
                retainedFloorSequence - 1L <= watermarkSequence,
        ) {
            "snapshot sequence metadata is invalid"
        }
        require(FEED_GENERATION_PATTERN.matches(feedGeneration)) { "feedGeneration is invalid" }
        require(OPAQUE_CURSOR_PATTERN.matches(projectsCursor) && OPAQUE_CURSOR_PATTERN.matches(tasksCursor)) {
            "snapshot change cursors are invalid"
        }
        validateSnapshotPage(nextCursor, complete, watermarkSequence, entities, tombstones)
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            requireSharedCacheBinding(database, expectedPairingBinding)
            clearPagedSnapshot(database)
            val values = ContentValues().apply {
                put("singleton_id", 1)
                put("snapshot_id", snapshotId)
                put("expires_at", expiresAt)
                put("watermark_sequence", watermarkSequence)
                put("retained_floor_sequence", retainedFloorSequence)
                put("feed_generation", feedGeneration)
                put("next_cursor", nextCursor)
                put("projects_cursor", projectsCursor)
                put("tasks_cursor", tasksCursor)
            }
            check(database.insertOrThrow(PAGED_SNAPSHOT_METADATA_TABLE, null, values) != -1L) {
                "unable to persist full snapshot metadata"
            }
            insertStagedSnapshotItems(database, snapshotId, watermarkSequence, entities, tombstones)
            if (complete) promotePagedSnapshot(database, snapshotId)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    /** Add a repeatable page; live cache promotion occurs only on the final page. */
    fun applyPagedSnapshotPage(
        snapshotId: String,
        nextCursor: String?,
        complete: Boolean,
        entities: List<SharedEntitySnapshot>,
        tombstones: List<SharedEntityTombstone>,
        expectedPairingBinding: String? = null,
    ) {
        require(SNAPSHOT_ID_PATTERN.matches(snapshotId)) { "snapshotId is invalid" }
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            requireSharedCacheBinding(database, expectedPairingBinding)
            val metadata = readPagedSnapshotMetadata(database)
                ?: throw IllegalStateException("no full snapshot transfer is staged")
            require(metadata.snapshotId == snapshotId) { "snapshot page belongs to a different transfer" }
            validateSnapshotPage(nextCursor, complete, metadata.watermarkSequence, entities, tombstones)
            insertStagedSnapshotItems(database, snapshotId, metadata.watermarkSequence, entities, tombstones)
            val values = ContentValues().apply { put("next_cursor", nextCursor) }
            check(database.update(
                PAGED_SNAPSHOT_METADATA_TABLE, values, "singleton_id = 1", null,
            ) == 1) { "full snapshot metadata is missing" }
            if (complete) promotePagedSnapshot(database, snapshotId)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    fun pagedSnapshotState(): PagedSnapshotState? =
        readPagedSnapshotMetadata(helper.readableDatabase)

    fun discardPagedSnapshot(expectedPairingBinding: String? = null) {
        val database = helper.writableDatabase
        database.beginTransaction()
        try {
            requireSharedCacheBinding(database, expectedPairingBinding)
            clearPagedSnapshot(database)
            database.setTransactionSuccessful()
        } finally {
            database.endTransaction()
        }
    }

    private fun validateSnapshotPage(
        nextCursor: String?,
        complete: Boolean,
        watermarkSequence: Long,
        entities: List<SharedEntitySnapshot>,
        tombstones: List<SharedEntityTombstone>,
    ) {
        require(if (complete) nextCursor == null else nextCursor != null) {
            "snapshot continuation cursor does not match completion state"
        }
        require(nextCursor == null || OPAQUE_CURSOR_PATTERN.matches(nextCursor)) {
            "snapshot continuation cursor is invalid"
        }
        require(entities.size + tombstones.size <= MAX_SNAPSHOT_PAGE_ITEMS) {
            "snapshot page exceeds its bounded record count"
        }
        entities.forEach {
            validateOpaqueEntitySnapshot(it, allowZeroSequence = true)
            require(it.syncSequence == watermarkSequence) { "snapshot entity is not at the snapshot watermark" }
        }
        tombstones.forEach {
            validateTombstone(it, allowZeroSequence = true)
            require(it.syncSequence == watermarkSequence) { "snapshot tombstone is not at the snapshot watermark" }
        }
        val identities = HashSet<String>()
        entities.forEach {
            require(identities.add(it.domain + ":" + it.aggregateId)) { "duplicate snapshot entity" }
        }
        tombstones.forEach {
            require(identities.add(it.domain + ":" + it.aggregateId)) { "entity and tombstone overlap in snapshot page" }
        }
    }

    private fun insertStagedSnapshotItems(
        database: SQLiteDatabase,
        snapshotId: String,
        watermarkSequence: Long,
        entities: List<SharedEntitySnapshot>,
        tombstones: List<SharedEntityTombstone>,
    ) {
        entities.forEach { entity ->
            val values = ContentValues().apply {
                put("snapshot_id", snapshotId)
                put("domain", entity.domain)
                put("aggregate_id", entity.aggregateId)
                put("version", entity.version)
                put("payload_json", entity.payloadJson)
                put("updated_at", entity.updatedAt)
                put("sync_sequence", watermarkSequence)
            }
            val inserted = database.insertWithOnConflict(
                PAGED_SNAPSHOT_ENTITIES_TABLE, null, values, SQLiteDatabase.CONFLICT_IGNORE,
            )
            if (inserted == -1L) {
                val same = database.rawQuery(
                    "SELECT version, payload_json, updated_at, sync_sequence FROM $PAGED_SNAPSHOT_ENTITIES_TABLE WHERE snapshot_id=? AND domain=? AND aggregate_id=?",
                    arrayOf(snapshotId, entity.domain, entity.aggregateId),
                ).use { cursor ->
                    cursor.moveToFirst() &&
                        cursor.getLong(0) == entity.version &&
                        cursor.getString(1) == entity.payloadJson &&
                        cursor.getString(2) == entity.updatedAt &&
                        cursor.getLong(3) == watermarkSequence
                }
                require(same) { "replayed snapshot entity differs from its committed copy" }
            }
        }
        tombstones.forEach { tombstone ->
            val values = ContentValues().apply {
                put("snapshot_id", snapshotId)
                put("domain", tombstone.domain)
                put("aggregate_id", tombstone.aggregateId)
                put("version", tombstone.version)
                put("sync_sequence", watermarkSequence)
            }
            val inserted = database.insertWithOnConflict(
                PAGED_SNAPSHOT_TOMBSTONES_TABLE, null, values, SQLiteDatabase.CONFLICT_IGNORE,
            )
            if (inserted == -1L) {
                val same = database.rawQuery(
                    "SELECT version, sync_sequence FROM $PAGED_SNAPSHOT_TOMBSTONES_TABLE WHERE snapshot_id=? AND domain=? AND aggregate_id=?",
                    arrayOf(snapshotId, tombstone.domain, tombstone.aggregateId),
                ).use { cursor ->
                    cursor.moveToFirst() &&
                        cursor.getLong(0) == tombstone.version &&
                        cursor.getLong(1) == watermarkSequence
                }
                require(same) { "replayed snapshot tombstone differs from its committed copy" }
            }
        }
    }

    private fun promotePagedSnapshot(database: SQLiteDatabase, snapshotId: String) {
        val metadata = readPagedSnapshotMetadata(database)
            ?: throw IllegalStateException("full snapshot metadata is missing")
        require(metadata.snapshotId == snapshotId) { "snapshot promotion identity mismatch" }
        val overlappingIdentity = database.rawQuery(
            """SELECT 1 FROM $PAGED_SNAPSHOT_ENTITIES_TABLE AS entity
               INNER JOIN $PAGED_SNAPSHOT_TOMBSTONES_TABLE AS tombstone
               ON entity.snapshot_id = tombstone.snapshot_id
               AND entity.domain = tombstone.domain
               AND entity.aggregate_id = tombstone.aggregate_id
               WHERE entity.snapshot_id = ? LIMIT 1""",
            arrayOf(snapshotId),
        ).use { cursor -> cursor.moveToFirst() }
        require(!overlappingIdentity) { "full snapshot contains both an entity and tombstone for one identity" }
        database.delete(ENTITY_CACHE_TABLE, null, null)
        database.delete(TOMBSTONE_CACHE_TABLE, null, null)
        database.execSQL(
            """INSERT INTO $ENTITY_CACHE_TABLE(domain, aggregate_id, version, payload_json, updated_at, sync_sequence)
               SELECT domain, aggregate_id, version, payload_json, updated_at, sync_sequence
               FROM $PAGED_SNAPSHOT_ENTITIES_TABLE WHERE snapshot_id = ?""",
            arrayOf(snapshotId),
        )
        database.execSQL(
            """INSERT INTO $TOMBSTONE_CACHE_TABLE(domain, aggregate_id, version, sync_sequence)
               SELECT domain, aggregate_id, version, sync_sequence
               FROM $PAGED_SNAPSHOT_TOMBSTONES_TABLE WHERE snapshot_id = ?""",
            arrayOf(snapshotId),
        )
        writeOpaqueSyncState(database, "projects", metadata.projectsCursor, metadata.watermarkSequence)
        writeOpaqueSyncState(database, "tasks", metadata.tasksCursor, metadata.watermarkSequence)
        clearPagedSnapshot(database)
    }

    private fun clearPagedSnapshot(database: SQLiteDatabase) {
        database.delete(PAGED_SNAPSHOT_ENTITIES_TABLE, null, null)
        database.delete(PAGED_SNAPSHOT_TOMBSTONES_TABLE, null, null)
        database.delete(PAGED_SNAPSHOT_METADATA_TABLE, null, null)
    }

    private fun requireSharedCacheBinding(database: SQLiteDatabase, expectedBinding: String?) {
        if (expectedBinding == null) return
        val current = database.rawQuery(
            "SELECT binding FROM $SHARED_CACHE_BINDING_TABLE WHERE singleton_id = 1",
            null,
        ).use { cursor -> if (cursor.moveToFirst()) cursor.getString(0) else null }
        require(current == expectedBinding) {
            "Bridge pairing changed during synchronization; refusing stale cache write"
        }
    }
    private fun readOpaqueSyncState(database: SQLiteDatabase, domain: String): OpaqueDomainSyncState? =
        database.rawQuery(
            "SELECT cursor, applied_sequence FROM $OPAQUE_SYNC_METADATA_TABLE WHERE domain = ?",
            arrayOf(domain),
        ).use { cursor ->
            if (!cursor.moveToFirst()) null else OpaqueDomainSyncState(
                domain = domain,
                cursor = cursor.getString(0),
                appliedSequence = cursor.getLong(1),
            )
        }

    private fun writeOpaqueSyncState(
        database: SQLiteDatabase,
        domain: String,
        cursor: String,
        appliedSequence: Long,
    ) {
        require(OPAQUE_CURSOR_PATTERN.matches(cursor)) { "opaque sync cursor is invalid" }
        val values = ContentValues().apply {
            put("domain", domain)
            put("cursor", cursor)
            put("applied_sequence", appliedSequence)
        }
        check(database.insertWithOnConflict(
            OPAQUE_SYNC_METADATA_TABLE, null, values, SQLiteDatabase.CONFLICT_REPLACE,
        ) != -1L) { "unable to persist opaque sync cursor" }
    }

    private fun readPagedSnapshotMetadata(database: SQLiteDatabase): PagedSnapshotState? =
        database.query(
            PAGED_SNAPSHOT_METADATA_TABLE,
            arrayOf(
                "snapshot_id", "expires_at", "watermark_sequence", "retained_floor_sequence",
                "feed_generation", "next_cursor", "projects_cursor", "tasks_cursor",
            ),
            "singleton_id = 1",
            null,
            null,
            null,
            null,
        ).use { cursor ->
            if (!cursor.moveToFirst()) null else PagedSnapshotState(
                snapshotId = cursor.getString(0),
                expiresAt = cursor.getString(1),
                watermarkSequence = cursor.getLong(2),
                retainedFloorSequence = cursor.getLong(3),
                feedGeneration = cursor.getString(4),
                nextCursor = if (cursor.isNull(5)) null else cursor.getString(5),
                projectsCursor = cursor.getString(6),
                tasksCursor = cursor.getString(7),
            )
        }

    fun cachedEntities(): List<SharedEntitySnapshot> = readCachedEntities(null, null)

    /** Bounded view for UI rendering; the durable cache itself remains complete. */
    fun cachedEntities(limit: Int): List<SharedEntitySnapshot> = readCachedEntities(null, limit)

    /** Read one domain without allowing a large project list to starve task visibility. */
    fun cachedEntities(domain: String, limit: Int): List<SharedEntitySnapshot> {
        require(domain == "projects" || domain == "tasks") { "unsupported shared entity domain" }
        return readCachedEntities(domain, limit)
    }

    private fun readCachedEntities(domain: String?, limit: Int?): List<SharedEntitySnapshot> {
        require(limit == null || limit in 1..MAX_CACHED_ENTITY_READ_LIMIT) {
            "cache read limit is out of range"
        }
        return helper.readableDatabase.query(
            ENTITY_CACHE_TABLE, null,
            domain?.let { "domain = ?" },
            domain?.let { arrayOf(it) },
            null, null, "domain ASC, aggregate_id ASC", limit?.toString(),
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        SharedEntitySnapshot(
                            domain = cursor.string("domain"),
                            aggregateId = cursor.string("aggregate_id"),
                            version = cursor.getLong(cursor.getColumnIndexOrThrow("version")),
                            payloadJson = cursor.string("payload_json"),
                            updatedAt = cursor.string("updated_at"),
                            syncSequence = cursor.getLong(cursor.getColumnIndexOrThrow("sync_sequence")),
                        ),
                    )
                }
            }
        }
    }

    fun cachedTombstones(): List<SharedEntityTombstone> =
        helper.readableDatabase.query(
            TOMBSTONE_CACHE_TABLE, null, null, null, null, null, "domain ASC, aggregate_id ASC",
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        SharedEntityTombstone(
                            domain = cursor.string("domain"),
                            aggregateId = cursor.string("aggregate_id"),
                            version = cursor.getLong(cursor.getColumnIndexOrThrow("version")),
                            syncSequence = cursor.getLong(cursor.getColumnIndexOrThrow("sync_sequence")),
                        ),
                    )
                }
            }
        }

    private fun readSyncCursor(database: SQLiteDatabase): Long =
        database.rawQuery("SELECT cursor FROM sync_metadata WHERE singleton_id = 1", null).use { cursor ->
            check(cursor.moveToFirst()) { "sync cursor metadata is missing" }
            cursor.getLong(0)
        }

    private fun writeSyncCursor(database: SQLiteDatabase, cursor: Long) {
        val values = ContentValues().apply { put("cursor", cursor) }
        check(database.update("sync_metadata", values, "singleton_id = 1", null) == 1) {
            "sync cursor metadata is missing"
        }
    }

    private fun readSequence(database: SQLiteDatabase, table: String, domain: String, aggregateId: String): Long? {
        require(table == ENTITY_CACHE_TABLE || table == TOMBSTONE_CACHE_TABLE)
        return database.rawQuery(
            "SELECT sync_sequence FROM $table WHERE domain = ? AND aggregate_id = ?",
            arrayOf(domain, aggregateId),
        ).use { cursor -> if (cursor.moveToFirst()) cursor.getLong(0) else null }
    }

    private fun writeEntity(database: SQLiteDatabase, entity: SharedEntitySnapshot) {
        val values = ContentValues().apply {
            put("domain", entity.domain)
            put("aggregate_id", entity.aggregateId)
            put("version", entity.version)
            put("payload_json", entity.payloadJson)
            put("updated_at", entity.updatedAt)
            put("sync_sequence", entity.syncSequence)
        }
        check(database.insertWithOnConflict(ENTITY_CACHE_TABLE, null, values, SQLiteDatabase.CONFLICT_REPLACE) != -1L) {
            "unable to persist shared entity cache row"
        }
    }

    private fun writeTombstone(database: SQLiteDatabase, tombstone: SharedEntityTombstone) {
        val values = ContentValues().apply {
            put("domain", tombstone.domain)
            put("aggregate_id", tombstone.aggregateId)
            put("version", tombstone.version)
            put("sync_sequence", tombstone.syncSequence)
        }
        check(database.insertWithOnConflict(TOMBSTONE_CACHE_TABLE, null, values, SQLiteDatabase.CONFLICT_REPLACE) != -1L) {
            "unable to persist sync tombstone cache row"
        }
    }

    private fun validateOpaqueEntitySnapshot(
        entity: SharedEntitySnapshot,
        allowZeroSequence: Boolean = false,
    ) {
        require(entity.domain == "projects" || entity.domain == "tasks") {
            "unsupported shared entity domain"
        }
        requireIdentifier("aggregateId", entity.aggregateId)
        require(entity.version >= 1L && (entity.syncSequence >= 1L || (allowZeroSequence && entity.syncSequence == 0L))) {
            "entity versions and sequences must be positive, except zero-watermark snapshots"
        }
        require(entity.updatedAt.isNotBlank()) { "entity updatedAt must not be blank" }
        require(entity.payloadJson.toByteArray(StandardCharsets.UTF_8).size <= MAX_SHARED_ENTITY_PAYLOAD_BYTES) {
            "shared entity payload exceeds the bounded cache limit"
        }
        JSONObject(entity.payloadJson)
    }

    private fun validateEntitySnapshot(entity: SharedEntitySnapshot) {
        require(entity.domain == "projects" || entity.domain == "tasks") { "unsupported shared entity domain" }
        requireIdentifier("aggregateId", entity.aggregateId)
        require(entity.version >= 1L && entity.syncSequence >= 1L) { "entity versions and sequences must be positive" }
        require(entity.updatedAt.isNotBlank()) { "entity updatedAt must not be blank" }
        require(entity.payloadJson.toByteArray(StandardCharsets.UTF_8).size <= OutboxOperation.MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES) {
            "entity payload exceeds the Core Lite journal limit"
        }
        require(JSONObject(entity.payloadJson).toString().isNotBlank()) { "entity payload must be a JSON object" }
    }

    private fun validateTombstone(
        tombstone: SharedEntityTombstone,
        allowZeroSequence: Boolean = false,
    ) {
        require(tombstone.domain == "projects" || tombstone.domain == "tasks") { "unsupported tombstone domain" }
        requireIdentifier("aggregateId", tombstone.aggregateId)
        require(tombstone.version >= 1L && (tombstone.syncSequence >= 1L || (allowZeroSequence && tombstone.syncSequence == 0L))) {
            "tombstone versions and sequences must be positive, except zero-watermark snapshots"
        }
    }

    /** Current logical serialized-byte usage, using the same envelope encoding as admission. */
    fun currentUsageBytes(): Long = currentSerializedUsage(helper.readableDatabase)

    /** Number of retained unacknowledged rows, including expired rows awaiting reconciliation. */
    fun pendingCount(): Int {
        helper.readableDatabase.rawQuery("SELECT COUNT(*) FROM $TABLE", null).use { cursor ->
            check(cursor.moveToFirst())
            return cursor.getInt(0)
        }
    }

    override fun close() {
        helper.close()
    }

    private fun queryEntries(
        selection: String,
        selectionArgs: Array<String>,
        limit: Int,
    ): List<PendingOutboxEntry> {
        val result = ArrayList<PendingOutboxEntry>(limit)
        helper.readableDatabase.query(
            TABLE,
            null,
            selection,
            selectionArgs,
            null,
            null,
            "rowid ASC",
            limit.toString(),
        ).use { cursor ->
            while (cursor.moveToNext()) result += readEntry(cursor)
        }
        return result
    }

    private fun readEntry(cursor: Cursor): PendingOutboxEntry {
        val operation = OutboxOperation.create(
            operationId = cursor.string("operation_id"),
            idempotencyKey = cursor.string("idempotency_key"),
            ownerId = cursor.string("owner_id"),
            deviceId = cursor.string("device_id"),
            sessionId = cursor.string("session_id"),
            domain = cursor.string("domain"),
            aggregateId = cursor.string("aggregate_id"),
            operationType = cursor.string("operation_type"),
            schemaVersion = cursor.getInt(cursor.getColumnIndexOrThrow("schema_version")),
            payload = cursor.getBlob(cursor.getColumnIndexOrThrow("payload")),
            baseVersion = cursor.nullableLong("base_version"),
            deviceSequence = cursor.nullableLong("device_sequence"),
            createdAtEpochMillis = cursor.getLong(cursor.getColumnIndexOrThrow("created_at_epoch_millis")),
            expiresAtEpochMillis = cursor.getLong(cursor.getColumnIndexOrThrow("expires_at_epoch_millis")),
            correlationId = cursor.nullableString("correlation_id"),
            causationId = cursor.nullableString("causation_id"),
        )
        val storedHash = cursor.string("payload_sha256")
        if (operation.payloadHashSha256 != storedHash) {
            throw OutboxIntegrityException("stored operation payload hash does not match its bytes")
        }
        val serialized = serializeEnvelope(operation)
        val storedSize = cursor.getLong(cursor.getColumnIndexOrThrow("serialized_size_bytes"))
        val storedFingerprint = cursor.string("fingerprint_sha256")
        if (serialized.size.toLong() != storedSize || sha256(serialized) != storedFingerprint) {
            throw OutboxIntegrityException("stored operation envelope failed integrity verification")
        }
        return PendingOutboxEntry(
            operation = operation,
            attemptCount = cursor.getInt(cursor.getColumnIndexOrThrow("attempt_count")),
            lastAttemptAtEpochMillis = cursor.nullableLong("last_attempt_at_epoch_millis"),
            serializedSizeBytes = storedSize,
        )
    }

    private fun operationValues(
        operation: OutboxOperation,
        serializedSize: Long,
        fingerprint: String,
    ): ContentValues = ContentValues().apply {
        put("operation_id", operation.operationId)
        put("idempotency_key", operation.idempotencyKey)
        put("owner_id", operation.ownerId)
        put("device_id", operation.deviceId)
        put("session_id", operation.sessionId)
        put("domain", operation.domain)
        put("aggregate_id", operation.aggregateId)
        put("operation_type", operation.operationType)
        put("schema_version", operation.schemaVersion)
        put("payload", operation.payload)
        put("payload_sha256", operation.payloadHashSha256)
        putNullableLong("base_version", operation.baseVersion)
        putNullableLong("device_sequence", operation.deviceSequence)
        put("created_at_epoch_millis", operation.createdAtEpochMillis)
        put("expires_at_epoch_millis", operation.expiresAtEpochMillis)
        putNullableString("correlation_id", operation.correlationId)
        putNullableString("causation_id", operation.causationId)
        put("serialized_size_bytes", serializedSize)
        put("fingerprint_sha256", fingerprint)
        put("attempt_count", 0)
        putNull("last_attempt_at_epoch_millis")
    }

    private fun findIdentity(
        database: SQLiteDatabase,
        column: String,
        value: String,
    ): ExistingIdentity? {
        // column is selected only from the two fixed constants at call sites.
        require(column == "operation_id" || column == "idempotency_key")
        return database.rawQuery(
            "SELECT operation_id, fingerprint_sha256 FROM $IDENTITY_HISTORY_TABLE WHERE $column = ?",
            arrayOf(value),
        ).use { cursor ->
            if (!cursor.moveToFirst()) null
            else ExistingIdentity(cursor.getString(0), cursor.getString(1))
        }
    }

    private fun currentSerializedUsage(database: SQLiteDatabase): Long {
        var total = 0L
        database.rawQuery("SELECT serialized_size_bytes FROM $TABLE", null).use { cursor ->
            while (cursor.moveToNext()) {
                val size = cursor.getLong(0)
                if (size <= 0L || Long.MAX_VALUE - total < size) return Long.MAX_VALUE
                total += size
            }
        }
        return total
    }

    private data class ExistingIdentity(
        val operationId: String,
        val fingerprintSha256: String,
    )

    private class OutboxDatabaseHelper(
        context: Context,
        name: String,
    ) : SQLiteOpenHelper(
        context,
        name,
        null,
        DATABASE_VERSION,
        DatabaseErrorHandler {
            // Never let SQLiteOpenHelper's default handler delete the durable queue.
            throw OutboxDatabaseCorruptException(
                "outbox database corruption detected; original database files were preserved",
            )
        },
    ) {
        override fun onConfigure(database: SQLiteDatabase) {
            super.onConfigure(database)
            database.setForeignKeyConstraintsEnabled(true)
        }

        override fun onCreate(database: SQLiteDatabase) {
            createCurrentSchema(database)
            createQuarantineTable(database)
            createSyncTables(database)
            createOpaqueSyncTables(database)
        }

        override fun onUpgrade(database: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
            if (oldVersion < 2 && newVersion >= 2) {
                database.execSQL(
                    "ALTER TABLE $TABLE ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count BETWEEN 0 AND 2147483647)",
                )
                database.execSQL(
                    "ALTER TABLE $TABLE ADD COLUMN last_attempt_at_epoch_millis INTEGER",
                )
                database.execSQL(
                    "CREATE INDEX IF NOT EXISTS idx_outbox_fifo ON $TABLE(created_at_epoch_millis, operation_id)",
                )
            }
            if (oldVersion < 3 && newVersion >= 3) {
                createIdentityHistory(database)
                database.execSQL(
                    "INSERT INTO $IDENTITY_HISTORY_TABLE(operation_id, idempotency_key, fingerprint_sha256, expires_at_epoch_millis) " +
                        "SELECT operation_id, idempotency_key, fingerprint_sha256, expires_at_epoch_millis FROM $TABLE",
                )
            }
            if (oldVersion < 4 && newVersion >= 4) {
                // Older rows may have been acknowledged before the 90-day identity
                // horizon was persisted. Conservatively retain their identities for
                // 90 days from this migration; new rows use createdAt + the horizon.
                val retentionDeadline = System.currentTimeMillis() + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS
                val values = ContentValues().apply {
                    put("expires_at_epoch_millis", retentionDeadline)
                }
                database.update(
                    IDENTITY_HISTORY_TABLE,
                    values,
                    "expires_at_epoch_millis < ?",
                    arrayOf(retentionDeadline.toString()),
                )
            }
            if (oldVersion < 5 && newVersion >= 5) {
                createQuarantineTable(database)
                val quarantinedAt = System.currentTimeMillis()
                database.execSQL(
                    "INSERT INTO $QUARANTINE_TABLE SELECT *, 'unsupported_domain', $quarantinedAt " +
                        "FROM $TABLE WHERE domain NOT IN ('projects', 'tasks')",
                )
                database.delete(TABLE, "domain NOT IN ('projects', 'tasks')", null)
            }
            if (oldVersion < 6 && newVersion >= 6) {
                createSyncTables(database)
            }
            if (oldVersion < 7 && newVersion >= 7) {
                createOpaqueSyncTables(database)
            }
            if (oldVersion < 8 && newVersion >= 8) {
                rebuildZeroWatermarkSequenceTables(database)
            }
            if (newVersion != DATABASE_VERSION) {
                throw SQLException("unsupported outbox database migration: $oldVersion -> $newVersion")
            }
        }

        private fun rebuildZeroWatermarkSequenceTables(database: SQLiteDatabase) {
            val definitions = listOf(
                ENTITY_CACHE_TABLE to """domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')), aggregate_id TEXT NOT NULL, version INTEGER NOT NULL CHECK (version >= 1), payload_json TEXT NOT NULL, updated_at TEXT NOT NULL, sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0), PRIMARY KEY(domain, aggregate_id)""",
                TOMBSTONE_CACHE_TABLE to """domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')), aggregate_id TEXT NOT NULL, version INTEGER NOT NULL CHECK (version >= 1), sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0), PRIMARY KEY(domain, aggregate_id)""",
                PAGED_SNAPSHOT_ENTITIES_TABLE to """snapshot_id TEXT NOT NULL, domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')), aggregate_id TEXT NOT NULL, version INTEGER NOT NULL CHECK (version >= 1), payload_json TEXT NOT NULL, updated_at TEXT NOT NULL, sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0), PRIMARY KEY(snapshot_id, domain, aggregate_id)""",
                PAGED_SNAPSHOT_TOMBSTONES_TABLE to """snapshot_id TEXT NOT NULL, domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')), aggregate_id TEXT NOT NULL, version INTEGER NOT NULL CHECK (version >= 1), sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0), PRIMARY KEY(snapshot_id, domain, aggregate_id)""",
            )
            val columns = mapOf(
                ENTITY_CACHE_TABLE to "domain, aggregate_id, version, payload_json, updated_at, sync_sequence",
                TOMBSTONE_CACHE_TABLE to "domain, aggregate_id, version, sync_sequence",
                PAGED_SNAPSHOT_ENTITIES_TABLE to "snapshot_id, domain, aggregate_id, version, payload_json, updated_at, sync_sequence",
                PAGED_SNAPSHOT_TOMBSTONES_TABLE to "snapshot_id, domain, aggregate_id, version, sync_sequence",
            )
            definitions.forEach { (table, definition) ->
                val replacement = "${table}_zero_watermark"
                database.execSQL("CREATE TABLE $replacement ($definition)")
                val columnList = columns.getValue(table)
                database.execSQL("INSERT INTO $replacement($columnList) SELECT $columnList FROM $table")
                database.execSQL("DROP TABLE $table")
                database.execSQL("ALTER TABLE $replacement RENAME TO $table")
            }
        }
        override fun onDowngrade(database: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
            throw SQLException("outbox database downgrade is not supported: $oldVersion -> $newVersion")
        }
    }

    companion object {
        const val DEFAULT_DATABASE_NAME = "glafira_android_outbox.db"
        const val DATABASE_VERSION = 8
        const val DEFAULT_BATCH_SIZE = 50
        const val MAX_BATCH_SIZE = 100

        private const val TABLE = "outbox_operations"
        private const val QUARANTINE_TABLE = "outbox_quarantine"
        private const val IDENTITY_HISTORY_TABLE = "outbox_identity_history"
        private const val MAX_IDENTIFIER_LENGTH = 128

        private fun createCurrentSchema(database: SQLiteDatabase) {
            database.execSQL(
                """CREATE TABLE $TABLE (
                    operation_id TEXT NOT NULL PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    owner_id TEXT NOT NULL,
                    device_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    domain TEXT NOT NULL,
                    aggregate_id TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
                    payload BLOB NOT NULL,
                    payload_sha256 TEXT NOT NULL,
                    base_version INTEGER CHECK (base_version IS NULL OR base_version >= 0),
                    device_sequence INTEGER CHECK (device_sequence IS NULL OR device_sequence > 0),
                    created_at_epoch_millis INTEGER NOT NULL CHECK (created_at_epoch_millis > 0),
                    expires_at_epoch_millis INTEGER NOT NULL CHECK (expires_at_epoch_millis > created_at_epoch_millis),
                    correlation_id TEXT,
                    causation_id TEXT,
                    serialized_size_bytes INTEGER NOT NULL CHECK (serialized_size_bytes > 0),
                    fingerprint_sha256 TEXT NOT NULL,
                    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count BETWEEN 0 AND 2147483647),
                    last_attempt_at_epoch_millis INTEGER
                )""",
            )
            database.execSQL(
                "CREATE INDEX idx_outbox_fifo ON $TABLE(created_at_epoch_millis, operation_id)",
            )
            createIdentityHistory(database)
        }

        private fun createQuarantineTable(database: SQLiteDatabase) {
            database.execSQL("CREATE TABLE $QUARANTINE_TABLE AS SELECT * FROM $TABLE WHERE 0")
            database.execSQL(
                "ALTER TABLE $QUARANTINE_TABLE ADD COLUMN quarantine_reason TEXT NOT NULL DEFAULT 'unsupported_domain'",
            )
            database.execSQL(
                "ALTER TABLE $QUARANTINE_TABLE ADD COLUMN quarantined_at_epoch_millis INTEGER NOT NULL DEFAULT 0",
            )
        }

        private const val SYNC_METADATA_TABLE = "sync_metadata"
        private const val ENTITY_CACHE_TABLE = "shared_entity_cache"
        private const val TOMBSTONE_CACHE_TABLE = "sync_tombstone_cache"
        private const val OPAQUE_SYNC_METADATA_TABLE = "sync_domain_metadata"
        private const val SHARED_CACHE_BINDING_TABLE = "sync_shared_cache_binding"
        private const val PAGED_SNAPSHOT_METADATA_TABLE = "sync_paged_snapshot_metadata"
        private const val PAGED_SNAPSHOT_ENTITIES_TABLE = "sync_paged_snapshot_entities"
        private const val PAGED_SNAPSHOT_TOMBSTONES_TABLE = "sync_paged_snapshot_tombstones"
        private val OPAQUE_CURSOR_PATTERN = Regex("^[A-Za-z0-9_-]{1,512}$")
        private val SNAPSHOT_ID_PATTERN = Regex("^[0-9a-f]{32}$")
        private val FEED_GENERATION_PATTERN = Regex("^[0-9a-f]{32}$")
        private const val MAX_SHARED_ENTITY_PAYLOAD_BYTES = 4 * 1024 * 1024
        private const val MAX_INCREMENTAL_PAGE_ITEMS = 100
        private const val MAX_SNAPSHOT_PAGE_ITEMS = 500
        private const val MAX_CACHED_ENTITY_READ_LIMIT = 500

        private fun createOpaqueSyncTables(database: SQLiteDatabase) {
            database.execSQL(
                """CREATE TABLE $SHARED_CACHE_BINDING_TABLE (
                    singleton_id INTEGER NOT NULL PRIMARY KEY CHECK (singleton_id = 1),
                    binding TEXT NOT NULL CHECK (length(binding) BETWEEN 1 AND 2048)
                )""",
            )
            database.execSQL(
                """CREATE TABLE $OPAQUE_SYNC_METADATA_TABLE (
                    domain TEXT NOT NULL PRIMARY KEY CHECK (domain IN ('projects', 'tasks')),
                    cursor TEXT NOT NULL CHECK (length(cursor) BETWEEN 1 AND 512),
                    applied_sequence INTEGER NOT NULL CHECK (applied_sequence >= 0)
                )""",
            )
            database.execSQL(
                """CREATE TABLE $PAGED_SNAPSHOT_METADATA_TABLE (
                    singleton_id INTEGER NOT NULL PRIMARY KEY CHECK (singleton_id = 1),
                    snapshot_id TEXT NOT NULL UNIQUE CHECK (length(snapshot_id) = 32),
                    expires_at TEXT NOT NULL,
                    watermark_sequence INTEGER NOT NULL CHECK (watermark_sequence >= 0),
                    retained_floor_sequence INTEGER NOT NULL CHECK (retained_floor_sequence >= 1),
                    feed_generation TEXT NOT NULL CHECK (length(feed_generation) = 32),
                    next_cursor TEXT CHECK (next_cursor IS NULL OR length(next_cursor) BETWEEN 1 AND 512),
                    projects_cursor TEXT NOT NULL CHECK (length(projects_cursor) BETWEEN 1 AND 512),
                    tasks_cursor TEXT NOT NULL CHECK (length(tasks_cursor) BETWEEN 1 AND 512)
                )""",
            )
            database.execSQL(
                """CREATE TABLE $PAGED_SNAPSHOT_ENTITIES_TABLE (
                    snapshot_id TEXT NOT NULL,
                    domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                    aggregate_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version >= 1),
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0),
                    PRIMARY KEY(snapshot_id, domain, aggregate_id)
                )""",
            )
            database.execSQL(
                """CREATE TABLE $PAGED_SNAPSHOT_TOMBSTONES_TABLE (
                    snapshot_id TEXT NOT NULL,
                    domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                    aggregate_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version >= 1),
                    sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0),
                    PRIMARY KEY(snapshot_id, domain, aggregate_id)
                )""",
            )
        }

        private fun createSyncTables(database: SQLiteDatabase) {
            database.execSQL(
                """CREATE TABLE $SYNC_METADATA_TABLE (
                    singleton_id INTEGER NOT NULL PRIMARY KEY CHECK (singleton_id = 1),
                    cursor INTEGER NOT NULL CHECK (cursor >= 0)
                )""",
            )
            database.execSQL("INSERT INTO $SYNC_METADATA_TABLE(singleton_id, cursor) VALUES (1, 0)")
            database.execSQL(
                """CREATE TABLE $ENTITY_CACHE_TABLE (
                    domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                    aggregate_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version >= 1),
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0),
                    PRIMARY KEY(domain, aggregate_id)
                )""",
            )
            database.execSQL(
                """CREATE TABLE $TOMBSTONE_CACHE_TABLE (
                    domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                    aggregate_id TEXT NOT NULL,
                    version INTEGER NOT NULL CHECK (version >= 1),
                    sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 0),
                    PRIMARY KEY(domain, aggregate_id)
                )""",
            )
        }


        private fun createIdentityHistory(database: SQLiteDatabase) {
            database.execSQL(
                """CREATE TABLE $IDENTITY_HISTORY_TABLE (
                    operation_id TEXT NOT NULL PRIMARY KEY,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    fingerprint_sha256 TEXT NOT NULL,
                    expires_at_epoch_millis INTEGER NOT NULL
                )""",
            )
        }

        /** Exact UTF-8 byte count used by both persisted accounting and budget admission. */
        internal fun serializedSizeBytes(operation: OutboxOperation): Long =
            serializeEnvelope(operation).size.toLong()

        internal fun envelopeFingerprintSha256(operation: OutboxOperation): String =
            sha256(serializeEnvelope(operation))

        private fun serializeEnvelope(operation: OutboxOperation): ByteArray {
            val text = buildString {
                append('{')
                append("\"aggregateId\":").append(quote(operation.aggregateId)).append(',')
                append("\"baseVersion\":").append(operation.baseVersion?.toString() ?: "null").append(',')
                append("\"causationId\":").append(operation.causationId?.let(::quote) ?: "null").append(',')
                append("\"correlationId\":").append(operation.correlationId?.let(::quote) ?: "null").append(',')
                append("\"createdAtEpochMillis\":").append(operation.createdAtEpochMillis).append(',')
                append("\"deviceId\":").append(quote(operation.deviceId)).append(',')
                append("\"deviceSequence\":").append(operation.deviceSequence?.toString() ?: "null").append(',')
                append("\"domain\":").append(quote(operation.domain)).append(',')
                append("\"expiresAtEpochMillis\":").append(operation.expiresAtEpochMillis).append(',')
                append("\"idempotencyKey\":").append(quote(operation.idempotencyKey)).append(',')
                append("\"operationId\":").append(quote(operation.operationId)).append(',')
                append("\"operationType\":").append(quote(operation.operationType)).append(',')
                append("\"ownerId\":").append(quote(operation.ownerId)).append(',')
                append("\"payload\":").append(String(operation.payload, StandardCharsets.UTF_8)).append(',')
                append("\"payloadHashSha256\":").append(quote(operation.payloadHashSha256)).append(',')
                append("\"schemaVersion\":").append(operation.schemaVersion).append(',')
                append("\"sessionId\":").append(quote(operation.sessionId))
                append('}')
            }
            return text.toByteArray(StandardCharsets.UTF_8)
        }

        private fun quote(value: String): String = buildString(value.length + 2) {
            append('"')
            value.forEach { character ->
                when (character) {
                    '"' -> append("\\\"")
                    '\\' -> append("\\\\")
                    '\b' -> append("\\b")
                    '\u000c' -> append("\\f")
                    '\n' -> append("\\n")
                    '\r' -> append("\\r")
                    '\t' -> append("\\t")
                    else -> if (character.code < 0x20) {
                        append("\\u")
                        append(character.code.toString(16).padStart(4, '0'))
                    } else append(character)
                }
            }
            append('"')
        }

        private fun sha256(bytes: ByteArray): String {
            val digest = MessageDigest.getInstance("SHA-256").digest(bytes)
            val alphabet = "0123456789abcdef"
            return buildString(digest.size * 2) {
                digest.forEach { byte ->
                    val value = byte.toInt() and 0xff
                    append(alphabet[value ushr 4])
                    append(alphabet[value and 0x0f])
                }
            }
        }

        private fun requireValidBatch(limit: Int) {
            require(limit in 1..MAX_BATCH_SIZE) { "batch limit must be between 1 and $MAX_BATCH_SIZE" }
        }

        private fun requireIdentifier(name: String, value: String) {
            require(value.isNotBlank() && value.length <= MAX_IDENTIFIER_LENGTH) {
                "$name must not be blank or exceed $MAX_IDENTIFIER_LENGTH characters"
            }
        }
    }
}

/** Authoritative shared entity returned by a Core sync snapshot or change batch. */
data class SharedEntitySnapshot(
    val domain: String,
    val aggregateId: String,
    val version: Long,
    val payloadJson: String,
    val updatedAt: String,
    val syncSequence: Long,
)

data class OpaqueDomainSyncState(
    val domain: String,
    val cursor: String,
    val appliedSequence: Long,
)

data class PagedSnapshotState(
    val snapshotId: String,
    val expiresAt: String,
    val watermarkSequence: Long,
    val retainedFloorSequence: Long,
    val feedGeneration: String,
    val nextCursor: String?,
    val projectsCursor: String,
    val tasksCursor: String,
)

/** Durable deletion marker returned by Core; prevents stale entity resurrection. */
data class SharedEntityTombstone(
    val domain: String,
    val aggregateId: String,
    val version: Long,
    val syncSequence: Long,
)

data class IncrementalSyncBatch(
    val entities: List<SharedEntitySnapshot>,
    val tombstones: List<SharedEntityTombstone>,
    val nextCursor: Long,
)

data class FullSyncSnapshot(
    val entities: List<SharedEntitySnapshot>,
    val tombstones: List<SharedEntityTombstone>,
    val cursor: Long,
)

/** One pending row plus durable retry metadata. */
data class PendingOutboxEntry(
    val operation: OutboxOperation,
    val attemptCount: Int,
    val lastAttemptAtEpochMillis: Long?,
    val serializedSizeBytes: Long,
)

/** One durable owner-visible terminal rejection moved out of the retryable queue. */
data class QuarantinedOutboxEntry(
    val entry: PendingOutboxEntry,
    val reason: String,
    val quarantinedAtEpochMillis: Long,
)

/** Retry metadata persisted before an outbound attempt starts. */
data class RetryMetadata(
    val attemptCount: Int,
    val lastAttemptAtEpochMillis: Long,
)

/**
 * Opaque acknowledgement token. Only the trusted receipt-verification boundary should
 * call [afterVerification]; transport responses alone are not durable acknowledgements.
 */
class VerifiedDurableAcknowledgement private constructor(
    val operationId: String,
    val idempotencyKey: String,
    val fingerprintSha256: String,
    val receiptId: String,
    val verifiedAtEpochMillis: Long,
) {
    companion object {
        internal fun afterVerification(
            operationId: String,
            idempotencyKey: String,
            fingerprintSha256: String,
            receiptId: String,
            verifiedAtEpochMillis: Long,
        ): VerifiedDurableAcknowledgement {
            require(operationId.isNotBlank() && idempotencyKey.isNotBlank()) {
                "acknowledgement identities must not be blank"
            }
            require(fingerprintSha256.matches(Regex("^[0-9a-f]{64}$"))) {
                "fingerprintSha256 must be a lowercase SHA-256 digest"
            }
            require(receiptId.isNotBlank()) { "receiptId must not be blank" }
            require(verifiedAtEpochMillis > 0L) { "verifiedAtEpochMillis must be positive" }
            return VerifiedDurableAcknowledgement(
                operationId,
                idempotencyKey,
                fingerprintSha256,
                receiptId,
                verifiedAtEpochMillis,
            )
        }
    }
}

class OutboxConflictException(message: String) : IllegalStateException(message)
class OutboxFullException(message: String) : IllegalStateException(message)
class OutboxOperationNotFoundException(operationId: String) :
    NoSuchElementException("outbox operation not found: $operationId")
class OutboxOperationExpiredException(message: String) : IllegalStateException(message)
class OutboxIntegrityException(message: String) : IllegalStateException(message)
class OutboxDatabaseCorruptException(message: String) : IllegalStateException(message)

private fun Cursor.string(column: String): String =
    getString(getColumnIndexOrThrow(column))

private fun Cursor.nullableString(column: String): String? {
    val index = getColumnIndexOrThrow(column)
    return if (isNull(index)) null else getString(index)
}

private fun Cursor.nullableLong(column: String): Long? {
    val index = getColumnIndexOrThrow(column)
    return if (isNull(index)) null else getLong(index)
}

private fun ContentValues.putNullableLong(key: String, value: Long?) {
    if (value == null) putNull(key) else put(key, value)
}

private fun ContentValues.putNullableString(key: String, value: String?) {
    if (value == null) putNull(key) else put(key, value)
}
