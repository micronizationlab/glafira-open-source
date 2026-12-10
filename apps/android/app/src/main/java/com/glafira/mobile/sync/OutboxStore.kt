package com.glafira.mobile.sync

import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.database.DatabaseErrorHandler
import android.database.SQLException
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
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
    ): RetryMetadata {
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
            database.setTransactionSuccessful()
            return RetryMetadata(nextCount, attemptedAtEpochMillis)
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
            if (newVersion != DATABASE_VERSION) {
                throw SQLException("unsupported outbox database migration: $oldVersion -> $newVersion")
            }
        }

        override fun onDowngrade(database: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
            throw SQLException("outbox database downgrade is not supported: $oldVersion -> $newVersion")
        }
    }

    companion object {
        const val DEFAULT_DATABASE_NAME = "glafira_android_outbox.db"
        const val DATABASE_VERSION = 5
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

/** One pending row plus durable retry metadata. */
data class PendingOutboxEntry(
    val operation: OutboxOperation,
    val attemptCount: Int,
    val lastAttemptAtEpochMillis: Long?,
    val serializedSizeBytes: Long,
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
