package com.glafira.mobile.sync

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteException
import androidx.test.core.app.ApplicationProvider
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.charset.StandardCharsets
import java.util.UUID

class OutboxStoreTest {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private val databaseNames = mutableListOf<String>()

    @After
    fun cleanDatabases() {
        databaseNames.forEach { context.deleteDatabase(it) }
    }

    private fun databaseName(): String =
        ("outbox-test-" + UUID.randomUUID() + ".db").also(databaseNames::add)

    private fun operation(
        operationId: String = "op-001",
        idempotencyKey: String = "idem-001",
        ownerId: String = "owner-001",
        text: String = "hello",
        createdAt: Long = 1_700_000_000_000L,
        expiresAt: Long = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
        baseVersion: Long? = 7L,
        deviceSequence: Long? = 3L,
        correlationId: String? = "corr-001",
        causationId: String? = "cause-001",
    ): OutboxOperation {
        val payload = ("{\"title\":\"" + text + "\"}")
            .toByteArray(StandardCharsets.UTF_8)
        return OutboxOperation.create(
            operationId = operationId,
            idempotencyKey = idempotencyKey,
            ownerId = ownerId,
            deviceId = "device-001",
            sessionId = "session-001",
            domain = "tasks",
            aggregateId = "task-001",
            operationType = "task.create",
            schemaVersion = 1,
            payload = payload,
            baseVersion = baseVersion,
            deviceSequence = deviceSequence,
            createdAtEpochMillis = createdAt,
            expiresAtEpochMillis = expiresAt,
            correlationId = correlationId,
            causationId = causationId,
        )
    }

    /**
     * The current schema permits 4,096 description code points and 64 labels of
     * 128 code points. JSON control-character escaping expands these valid values
     * beyond Core Lite's 64 KiB journal limit while remaining under the 1 MiB
     * transport limit, so this exercises the real OutboxStore admission guard.
     */
    private fun oversizedSchemaValidOperation(): OutboxOperation {
        val escapedControl = "\\u0001"
        val payload = buildString {
            append("{\"description\":\"")
            append(escapedControl.repeat(4096))
            append("\",\"labels\":[")
            repeat(64) { index ->
                if (index > 0) append(',')
                append('"')
                append(escapedControl.repeat(128))
                append('"')
            }
            append("],\"title\":\"")
            append("x".repeat(240))
            append("\"}")
        }.toByteArray(StandardCharsets.UTF_8)
        return OutboxOperation.create(
            operationId = "op-oversized",
            idempotencyKey = "idem-oversized",
            ownerId = "owner-001",
            deviceId = "device-001",
            sessionId = "session-001",
            domain = "tasks",
            aggregateId = "task-oversized",
            operationType = "task.create",
            schemaVersion = 1,
            payload = payload,
            createdAtEpochMillis = 1_700_000_000_000L,
            expiresAtEpochMillis = 1_700_000_001_000L,
        )
    }

    private fun insert(store: OutboxStore, operation: OutboxOperation): Boolean =
        store.insert(operation, nowEpochMillis = operation.createdAtEpochMillis + 1L)

    @Test
    fun insertsAndReopensExactImmutableEnvelope() {
        val name = databaseName()
        val original = operation()
        val store = OutboxStore(context, databaseName = name)
        assertTrue(insert(store, original))
        store.close()

        val reopened = OutboxStore(context, databaseName = name)
        val entry = reopened.listPending(ownerId = original.ownerId, nowEpochMillis = original.createdAtEpochMillis + 1L).single()
        assertEquals(original.operationId, entry.operation.operationId)
        assertEquals(original.idempotencyKey, entry.operation.idempotencyKey)
        assertEquals(original.ownerId, entry.operation.ownerId)
        assertEquals(original.deviceId, entry.operation.deviceId)
        assertEquals(original.sessionId, entry.operation.sessionId)
        assertEquals(original.domain, entry.operation.domain)
        assertEquals(original.aggregateId, entry.operation.aggregateId)
        assertEquals(original.operationType, entry.operation.operationType)
        assertEquals(original.schemaVersion, entry.operation.schemaVersion)
        assertArrayEquals(original.payload, entry.operation.payload)
        assertEquals(original.payloadHashSha256, entry.operation.payloadHashSha256)
        assertEquals(original.baseVersion, entry.operation.baseVersion)
        assertEquals(original.deviceSequence, entry.operation.deviceSequence)
        assertEquals(original.createdAtEpochMillis, entry.operation.createdAtEpochMillis)
        assertEquals(original.expiresAtEpochMillis, entry.operation.expiresAtEpochMillis)
        assertEquals(original.correlationId, entry.operation.correlationId)
        assertEquals(original.causationId, entry.operation.causationId)
        assertEquals(0, entry.attemptCount)
        assertNull(entry.lastAttemptAtEpochMillis)
        assertEquals(1, reopened.pendingCount())
        reopened.close()
    }

    @Test
    fun exactDuplicateInsertIsIdempotent() {
        val store = OutboxStore(context, databaseName = databaseName())
        val accepted = operation()

        assertTrue(insert(store, accepted))
        assertFalse(insert(store, operation()))
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun conflictingOperationIdOrIdempotencyKeyIsRejected() {
        val store = OutboxStore(context, databaseName = databaseName())
        insert(store, operation())

        assertThrows(OutboxConflictException::class.java) {
            insert(store, operation(operationId = "op-001", idempotencyKey = "idem-002", text = "changed"))
        }
        assertThrows(OutboxConflictException::class.java) {
            insert(store, operation(operationId = "op-002", idempotencyKey = "idem-001", text = "changed"))
        }
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun returnsDeterministicBoundedFifoWithoutRemovingRows() {
        val store = OutboxStore(context, databaseName = databaseName())
        insert(store, operation(operationId = "op-003", idempotencyKey = "idem-003", createdAt = 3000L))
        insert(store, operation(operationId = "op-001", idempotencyKey = "idem-001", createdAt = 1000L))
        insert(store, operation(operationId = "op-002", idempotencyKey = "idem-002", createdAt = 2000L))

        val firstBatch = store.listPending(ownerId = "owner-001", limit = 2, nowEpochMillis = 4000L)
        assertEquals(listOf("op-003", "op-001"), firstBatch.map { it.operation.operationId })
        assertEquals(3, store.pendingCount())
        assertThrows(IllegalArgumentException::class.java) {
            store.listPending(ownerId = "owner-001", limit = OutboxStore.MAX_BATCH_SIZE + 1, nowEpochMillis = 4000L)
        }
        store.close()
    }

    @Test
    fun pendingAndExpiredQueriesAreScopedToTheRequestedOwner() {
        val store = OutboxStore(context, databaseName = databaseName())
        insert(store, operation(operationId = "op-owner-a", idempotencyKey = "idem-owner-a", ownerId = "owner-a"))
        insert(store, operation(operationId = "op-owner-b", idempotencyKey = "idem-owner-b", ownerId = "owner-b"))

        assertEquals(listOf("op-owner-a"), store.listPending(ownerId = "owner-a", nowEpochMillis = 1_700_000_000_001L).map { it.operation.operationId })
        assertEquals(listOf("op-owner-b"), store.listPending(ownerId = "owner-b", nowEpochMillis = 1_700_000_000_001L).map { it.operation.operationId })
        val expiry = 1_700_000_000_000L + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS
        assertEquals(
            listOf("op-owner-a"),
            store.listExpiredForReconciliation(ownerId = "owner-a", nowEpochMillis = expiry)
                .map { it.operation.operationId },
        )
        store.close()
    }

    @Test
    fun acknowledgedIdentityCannotBeReusedWithinHorizonAndOldReceiptCannotDeleteNewEnvelope() {
        val store = OutboxStore(context, databaseName = databaseName())
        val original = operation(expiresAt = 1_700_000_060_000L)
        insert(store, original)
        val oldReceipt = VerifiedDurableAcknowledgement.afterVerification(
            operationId = original.operationId,
            idempotencyKey = original.idempotencyKey,
            fingerprintSha256 = OutboxStore.envelopeFingerprintSha256(original),
            receiptId = "receipt-old",
            verifiedAtEpochMillis = original.createdAtEpochMillis + 2L,
        )
        assertTrue(store.acknowledge(oldReceipt))

        val beforeHorizon = operation(
            text = "changed",
            createdAt = original.createdAtEpochMillis + 60_001L,
            expiresAt = original.createdAtEpochMillis + 120_001L,
        )
        assertThrows(OutboxConflictException::class.java) {
            insert(store, beforeHorizon)
        }

        val afterHorizonCreatedAt =
            original.createdAtEpochMillis + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS + 1L
        val afterHorizon = operation(
            text = "changed",
            createdAt = afterHorizonCreatedAt,
            expiresAt = afterHorizonCreatedAt + 1_000L,
        )
        insert(store, afterHorizon)
        assertFalse(store.acknowledge(oldReceipt))
        assertEquals(1, store.pendingCount())
        assertArrayEquals(afterHorizon.payload, store.listPending(
            ownerId = afterHorizon.ownerId,
            nowEpochMillis = afterHorizon.createdAtEpochMillis + 1L,
        ).single().operation.payload)
        store.close()
    }
    @Test
    fun unresolvedExpiredOperationKeepsItsIdentityReserved() {
        val store = OutboxStore(context, databaseName = databaseName())
        val unresolved = operation(expiresAt = 1_700_000_000_100L)
        insert(store, unresolved)
        val attemptedReuse = operation(
            text = "new content",
            createdAt = unresolved.expiresAtEpochMillis + 1L,
            expiresAt = unresolved.expiresAtEpochMillis + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS,
        )
        assertThrows(OutboxConflictException::class.java) {
            insert(store, attemptedReuse)
        }
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun coreLiteJournalPayloadSizePredicateEnforcesExact64KiBBoundary() {
        val limit = OutboxOperation.MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES
        assertTrue(OutboxOperation.isCoreLiteJournalPayloadCompatible(limit))
        assertFalse(OutboxOperation.isCoreLiteJournalPayloadCompatible(limit + 1))
        assertFalse(OutboxOperation.isCoreLiteJournalPayloadCompatible(Int.MAX_VALUE))
        assertThrows(IllegalArgumentException::class.java) {
            OutboxOperation.isCoreLiteJournalPayloadCompatible(-1)
        }
    }

    @Test
    fun schemaValidPayloadAboveCoreLiteLimitIsRejectedBeforePersistence() {
        val oversized = oversizedSchemaValidOperation()
        assertTrue(oversized.payload.size > OutboxOperation.MAX_CORE_LITE_JOURNAL_PAYLOAD_BYTES)
        assertFalse(oversized.isCoreLiteJournalCompatible)

        val store = OutboxStore(context, databaseName = databaseName())
        val rejection = assertThrows(IllegalArgumentException::class.java) {
            insert(store, oversized)
        }
        assertEquals("operation payload exceeds the Core Lite 64 KiB journal limit", rejection.message)
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun exactSerializedBudgetBoundaryIsAdmittedAndNextOperationIsRejected() {
        val first = operation()
        val exactSize = OutboxStore.serializedSizeBytes(first)
        val store = OutboxStore(context, OutboxBudget(limitBytes = exactSize), databaseName())

        assertTrue(insert(store, first))
        assertEquals(exactSize, store.currentUsageBytes())
        assertThrows(OutboxFullException::class.java) {
            insert(store, operation(operationId = "op-002", idempotencyKey = "idem-002"))
        }
        // An exact duplicate consumes no additional capacity.
        assertFalse(insert(store, operation()))
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun acknowledgementMustMatchBothOperationAndIdempotencyIdentity() {
        val store = OutboxStore(context, databaseName = databaseName())
        val accepted = operation()
        insert(store, accepted)

        val wrongOperation = VerifiedDurableAcknowledgement.afterVerification(
            operationId = "op-unknown",
            idempotencyKey = accepted.idempotencyKey,
            fingerprintSha256 = OutboxStore.envelopeFingerprintSha256(accepted),
            receiptId = "receipt-001",
            verifiedAtEpochMillis = accepted.createdAtEpochMillis + 10L,
        )
        val wrongKey = VerifiedDurableAcknowledgement.afterVerification(
            operationId = accepted.operationId,
            idempotencyKey = "idem-other",
            fingerprintSha256 = OutboxStore.envelopeFingerprintSha256(accepted),
            receiptId = "receipt-002",
            verifiedAtEpochMillis = accepted.createdAtEpochMillis + 11L,
        )
        assertFalse(store.acknowledge(wrongOperation))
        assertFalse(store.acknowledge(wrongKey))
        assertEquals(1, store.pendingCount())

        val verified = VerifiedDurableAcknowledgement.afterVerification(
            operationId = accepted.operationId,
            idempotencyKey = accepted.idempotencyKey,
            fingerprintSha256 = OutboxStore.envelopeFingerprintSha256(accepted),
            receiptId = "receipt-003",
            verifiedAtEpochMillis = accepted.createdAtEpochMillis + 12L,
        )
        assertTrue(store.acknowledge(verified))
        assertFalse(store.acknowledge(verified))
        assertEquals(0, store.pendingCount())
        assertEquals(0L, store.currentUsageBytes())
        store.close()
    }

    @Test
    fun retryMetadataSurvivesStoreReopenWithoutChangingOperation() {
        val name = databaseName()
        val accepted = operation()
        val firstStore = OutboxStore(context, databaseName = name)
        insert(firstStore, accepted)
        val attemptedAt = accepted.createdAtEpochMillis + 100L
        assertEquals(RetryMetadata(1, attemptedAt), firstStore.recordAttempt(accepted.operationId, attemptedAt))
        firstStore.close()

        val reopened = OutboxStore(context, databaseName = name)
        val entry = reopened.listPending(ownerId = accepted.ownerId, nowEpochMillis = attemptedAt + 1L).single()
        assertEquals(1, entry.attemptCount)
        assertEquals(attemptedAt, entry.lastAttemptAtEpochMillis)
        assertEquals(accepted.payloadHashSha256, entry.operation.payloadHashSha256)
        assertArrayEquals(accepted.payload, entry.operation.payload)
        reopened.close()
    }

    @Test
    fun expiredOperationsAreAvailableOnlyForReconciliationAndCannotBeRetried() {
        val store = OutboxStore(context, databaseName = databaseName())
        val accepted = operation(expiresAt = 1_700_000_001_000L)
        insert(store, accepted)
        val now = accepted.expiresAtEpochMillis

        assertTrue(store.listPending(ownerId = accepted.ownerId, nowEpochMillis = now).isEmpty())
        assertEquals(accepted.operationId, store.listExpiredForReconciliation(ownerId = accepted.ownerId, nowEpochMillis = now).single().operation.operationId)
        assertThrows(OutboxOperationExpiredException::class.java) {
            store.recordAttempt(accepted.operationId, now)
        }
        assertEquals(1, store.pendingCount())
        store.close()
    }

    @Test
    fun missingOperationCannotRecordAttempt() {
        val store = OutboxStore(context, databaseName = databaseName())
        assertThrows(OutboxOperationNotFoundException::class.java) {
            store.recordAttempt("op-missing", 1_700_000_000_100L)
        }
        store.close()
    }

    @Test
    fun failedInsertTransactionLeavesNoPartialRow() {
        val name = databaseName()
        val store = OutboxStore(context, databaseName = name)
        assertEquals(0, store.pendingCount())
        val database = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TRIGGER reject_outbox_insert
               BEFORE INSERT ON outbox_operations
               BEGIN SELECT RAISE(ABORT, 'forced transaction failure'); END""",
        )
        database.close()

        assertThrows(SQLiteException::class.java) { insert(store, operation()) }
        assertEquals(0, store.pendingCount())
        store.close()
    }

    @Test
    fun corruptDatabaseIsNotSilentlyDeletedBySQLiteOpenHelper() {
        val name = databaseName()
        val initial = OutboxStore(context, databaseName = name)
        initial.close()

        val databaseFile = context.getDatabasePath(name)
        databaseFile.writeBytes("corrupt sqlite header".toByteArray(StandardCharsets.UTF_8))

        val reopened = OutboxStore(context, databaseName = name)
        assertThrows(OutboxDatabaseCorruptException::class.java) {
            reopened.pendingCount()
        }
        assertTrue(databaseFile.exists())
        assertTrue(databaseFile.length() > 0L)
        reopened.close()
    }

    @Test
    fun versionOneDatabaseQuarantinesLegacyPrivateRowsAndAddsRetryMetadata() {
        val name = databaseName()
        val database = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TABLE outbox_operations (
                operation_id TEXT NOT NULL PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE,
                owner_id TEXT NOT NULL,
                device_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                domain TEXT NOT NULL,
                aggregate_id TEXT NOT NULL,
                operation_type TEXT NOT NULL,
                schema_version INTEGER NOT NULL,
                payload BLOB NOT NULL,
                payload_sha256 TEXT NOT NULL,
                base_version INTEGER,
                device_sequence INTEGER,
                created_at_epoch_millis INTEGER NOT NULL,
                expires_at_epoch_millis INTEGER NOT NULL,
                correlation_id TEXT,
                causation_id TEXT,
                serialized_size_bytes INTEGER NOT NULL,
                fingerprint_sha256 TEXT NOT NULL
            )""",
        )
        val legacyOperation = operation(
            operationId = "op-legacy",
            idempotencyKey = "idem-legacy",
            createdAt = 1_700_000_000_000L,
            expiresAt = 1_700_000_000_001L,
        )
        val legacy = ContentValues().apply {
            put("operation_id", "op-legacy")
            put("idempotency_key", "idem-legacy")
            put("owner_id", "owner-001")
            put("device_id", "device-001")
            put("session_id", "session-001")
            put("domain", "notes")
            put("aggregate_id", "note-001")
            put("operation_type", "note.create")
            put("schema_version", 1)
            put("payload", legacyOperation.payload)
            put("payload_sha256", legacyOperation.payloadHashSha256)
            put("base_version", 1L)
            put("device_sequence", 1L)
            put("created_at_epoch_millis", 1_700_000_000_000L)
            put("expires_at_epoch_millis", 1_700_000_000_001L)
            putNull("correlation_id")
            putNull("causation_id")
            put("serialized_size_bytes", OutboxStore.serializedSizeBytes(legacyOperation))
            put("fingerprint_sha256", OutboxStore.envelopeFingerprintSha256(legacyOperation))
        }
        database.insertOrThrow("outbox_operations", null, legacy)
        database.version = 1
        database.close()

        val upgraded = OutboxStore(context, databaseName = name)
        assertEquals(0, upgraded.pendingCount())
        assertTrue(upgraded.listPending(
            ownerId = legacyOperation.ownerId,
            nowEpochMillis = legacyOperation.createdAtEpochMillis + 1L,
        ).isEmpty())
        assertTrue(upgraded.listExpiredForReconciliation(
            ownerId = legacyOperation.ownerId,
            nowEpochMillis = legacyOperation.expiresAtEpochMillis,
        ).isEmpty())
        upgraded.close()

        val migrated = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        assertEquals(OutboxStore.DATABASE_VERSION, migrated.version)
        migrated.rawQuery(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='sync_domain_metadata'",
            null,
        ).use { cursor -> assertTrue(cursor.moveToFirst()) }
        migrated.rawQuery(
            "SELECT domain, operation_type, payload, payload_sha256, attempt_count, last_attempt_at_epoch_millis, quarantine_reason, quarantined_at_epoch_millis " +
                "FROM outbox_quarantine WHERE operation_id = ?",
            arrayOf("op-legacy"),
        ).use { cursor ->
            assertTrue(cursor.moveToFirst())
            assertEquals("notes", cursor.getString(0))
            assertEquals("note.create", cursor.getString(1))
            assertArrayEquals(legacyOperation.payload, cursor.getBlob(2))
            assertEquals(legacyOperation.payloadHashSha256, cursor.getString(3))
            assertEquals(0, cursor.getInt(4))
            assertTrue(cursor.isNull(5))
            assertEquals("unsupported_domain", cursor.getString(6))
            assertTrue(cursor.getLong(7) > 0L)
        }
        migrated.rawQuery(
            "SELECT operation_id FROM outbox_operations WHERE operation_id = ?",
            arrayOf("op-legacy"),
        ).use { cursor ->
            assertFalse(cursor.moveToFirst())
        }
        migrated.close()
    }

    @Test
    fun terminalRejectionMovesAtomicallyToDurableOwnerVisibleQuarantine() {
        val store = OutboxStore(context, databaseName = databaseName())
        val accepted = operation()
        insert(store, accepted)

        assertTrue(store.quarantine(accepted.operationId, "permission_revoked", accepted.createdAtEpochMillis + 10L))
        assertEquals(0, store.pendingCount())
        assertEquals(0L, store.currentUsageBytes())
        val quarantined = store.listQuarantined(accepted.ownerId).single()
        assertEquals(accepted.operationId, quarantined.entry.operation.operationId)
        assertEquals(accepted.idempotencyKey, quarantined.entry.operation.idempotencyKey)
        assertEquals("permission_revoked", quarantined.reason)
        assertEquals(accepted.createdAtEpochMillis + 10L, quarantined.quarantinedAtEpochMillis)

        // Moving the row does not release its idempotency identity for reuse.
        assertThrows(OutboxConflictException::class.java) {
            insert(store, operation(text = "revised"))
        }
        store.close()
    }

    @Test
    fun quarantineFailureRollsBackWithoutDeletingPendingOperation() {
        val name = databaseName()
        val store = OutboxStore(context, databaseName = name)
        val accepted = operation()
        insert(store, accepted)
        val database = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TRIGGER reject_quarantine_insert
               BEFORE INSERT ON outbox_quarantine
               BEGIN SELECT RAISE(ABORT, 'forced quarantine failure'); END""",
        )
        database.close()

        assertThrows(SQLiteException::class.java) {
            store.quarantine(accepted.operationId, "permission_revoked", accepted.createdAtEpochMillis + 10L)
        }
        assertEquals(1, store.pendingCount())
        assertTrue(store.listQuarantined(accepted.ownerId).isEmpty())
        store.close()
    }


    @Test
    fun changingBridgePairingClearsOnlySharedCacheAndSyncState() {
        val store = OutboxStore(context, databaseName = databaseName())
        assertTrue(store.ensureSharedCacheBinding("https://mother-a.example:8765\ndevice-identity\nsha256:" + "a".repeat(64)))
        store.beginPagedSnapshot(
            "a".repeat(32), "2026-12-13T00:30:00Z", 5L, 1L, "b".repeat(32),
            "projects_cursor_5", "tasks_cursor_5", null, true,
            listOf(
                SharedEntitySnapshot(
                    "projects", "project-old", 1L, """{"name":"Old"}""",
                    "2026-12-13T00:00:00Z", 5L,
                ),
            ),
            emptyList(),
        )
        assertFalse(store.ensureSharedCacheBinding("https://mother-a.example:8765\ndevice-identity\nsha256:" + "a".repeat(64)))
        assertEquals(listOf("project-old"), store.cachedEntities().map { it.aggregateId })

        assertTrue(store.ensureSharedCacheBinding("https://mother-b.example:8765\ndevice-identity\nsha256:" + "c".repeat(64)))
        assertTrue(store.cachedEntities().isEmpty())
        assertTrue(store.cachedTombstones().isEmpty())
        assertNull(store.domainSyncState("projects"))
        assertNull(store.domainSyncState("tasks"))
        assertNull(store.pagedSnapshotState())
        store.close()
    }

    @Test
    fun zeroWatermarkSnapshotSurvivesVersionSevenSchemaMigration() {
        val name = databaseName()
        val initialized = OutboxStore(context, databaseName = name)
        assertEquals(0, initialized.pendingCount())
        initialized.close()

        val legacy = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        legacy.execSQL("DROP TABLE shared_entity_cache")
        legacy.execSQL("DROP TABLE sync_tombstone_cache")
        legacy.execSQL("DROP TABLE sync_paged_snapshot_entities")
        legacy.execSQL("DROP TABLE sync_paged_snapshot_tombstones")
        legacy.execSQL(
            """CREATE TABLE shared_entity_cache (
                domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                aggregate_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK (version >= 1),
                payload_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 1),
                PRIMARY KEY(domain, aggregate_id)
            )""",
        )
        legacy.execSQL(
            """CREATE TABLE sync_tombstone_cache (
                domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                aggregate_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK (version >= 1),
                sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 1),
                PRIMARY KEY(domain, aggregate_id)
            )""",
        )
        legacy.execSQL(
            """CREATE TABLE sync_paged_snapshot_entities (
                snapshot_id TEXT NOT NULL,
                domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                aggregate_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK (version >= 1),
                payload_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 1),
                PRIMARY KEY(snapshot_id, domain, aggregate_id)
            )""",
        )
        legacy.execSQL(
            """CREATE TABLE sync_paged_snapshot_tombstones (
                snapshot_id TEXT NOT NULL,
                domain TEXT NOT NULL CHECK (domain IN ('projects', 'tasks')),
                aggregate_id TEXT NOT NULL,
                version INTEGER NOT NULL CHECK (version >= 1),
                sync_sequence INTEGER NOT NULL CHECK (sync_sequence >= 1),
                PRIMARY KEY(snapshot_id, domain, aggregate_id)
            )""",
        )
        legacy.version = 7
        legacy.close()

        val migrated = OutboxStore(context, databaseName = name)
        migrated.beginPagedSnapshot(
            snapshotId = "a".repeat(32),
            expiresAt = "2026-12-13T01:00:00Z",
            watermarkSequence = 0L,
            retainedFloorSequence = 1L,
            feedGeneration = "b".repeat(32),
            projectsCursor = "projects_cursor_0",
            tasksCursor = "tasks_cursor_0",
            nextCursor = null,
            complete = true,
            entities = listOf(
                SharedEntitySnapshot(
                    "projects", "project-before-feed", 1L, """{"name":"Migrated"}""",
                    "2026-12-13T00:00:00Z", 0L,
                ),
            ),
            tombstones = listOf(
                SharedEntityTombstone("projects", "project-deleted-before-feed", 1L, 0L),
            ),
        )

        assertEquals(0L, migrated.domainSyncState("projects")?.appliedSequence)
        assertEquals("project-before-feed", migrated.cachedEntities("projects", 10).single().aggregateId)
        assertEquals(0L, migrated.cachedEntities("projects", 10).single().syncSequence)
        assertEquals("project-deleted-before-feed", migrated.cachedTombstones().single().aggregateId)
        assertEquals(0L, migrated.cachedTombstones().single().syncSequence)
        migrated.close()
    }

    @Test
    fun stalePairingCannotCommitAStagedSnapshotAfterCacheRebind() {
        val store = OutboxStore(context, databaseName = databaseName())
        assertTrue(store.ensureSharedCacheBinding("bridge-a"))
        assertTrue(store.ensureSharedCacheBinding("bridge-b"))

        assertThrows(IllegalArgumentException::class.java) {
            store.beginPagedSnapshot(
                snapshotId = "c".repeat(32),
                expiresAt = "2026-12-13T01:00:00Z",
                watermarkSequence = 5L,
                retainedFloorSequence = 1L,
                feedGeneration = "d".repeat(32),
                projectsCursor = "projects_cursor_5",
                tasksCursor = "tasks_cursor_5",
                nextCursor = null,
                complete = true,
                entities = emptyList(),
                tombstones = emptyList(),
                expectedPairingBinding = "bridge-a",
            )
        }
        assertNull(store.pagedSnapshotState())
        assertNull(store.domainSyncState("projects"))
        store.close()
    }

    @Test
    fun opaqueCursorsAreStoredPerDomainAndIncrementalPagesCommitAtomically() {
        val store = OutboxStore(context, databaseName = databaseName())
        val baseline = SharedEntitySnapshot(
            "projects", "project-001", 1L, """{"name":"baseline"}""",
            "2026-12-13T00:00:00Z", 10L,
        )
        store.beginPagedSnapshot(
            snapshotId = "a".repeat(32),
            expiresAt = "2026-12-13T00:30:00Z",
            watermarkSequence = 10L,
            retainedFloorSequence = 1L,
            feedGeneration = "b".repeat(32),
            projectsCursor = "projects_cursor_10",
            tasksCursor = "tasks_cursor_10",
            nextCursor = null,
            complete = true,
            entities = listOf(baseline),
            tombstones = emptyList(),
        )
        assertEquals("projects_cursor_10", store.domainSyncState("projects")?.cursor)
        assertEquals("tasks_cursor_10", store.domainSyncState("tasks")?.cursor)

        val updated = SharedEntitySnapshot(
            "projects", "project-001", 2L, """{"name":"updated"}""",
            "2026-12-13T00:00:01Z", 11L,
        )
        val deleted = SharedEntityTombstone("projects", "project-deleted", 1L, 12L)
        store.applyOpaqueIncrementalPage(
            domain = "projects",
            nextCursor = "projects_cursor_12",
            windowWatermark = 12L,
            complete = true,
            entities = listOf(updated),
            tombstones = listOf(deleted),
        )

        assertEquals(
            OpaqueDomainSyncState("projects", "projects_cursor_12", 12L),
            store.domainSyncState("projects"),
        )
        assertEquals(
            OpaqueDomainSyncState("tasks", "tasks_cursor_10", 10L),
            store.domainSyncState("tasks"),
        )
        assertEquals("updated", JSONObject(store.cachedEntities().single().payloadJson).getString("name"))
        assertEquals(listOf("project-deleted"), store.cachedTombstones().map { it.aggregateId })

        // Replaying the same page is idempotent and does not roll either domain cursor back.
        store.applyOpaqueIncrementalPage(
            domain = "projects",
            nextCursor = "projects_cursor_12",
            windowWatermark = 12L,
            complete = true,
            entities = listOf(updated),
            tombstones = listOf(deleted),
        )
        assertEquals("projects_cursor_12", store.domainSyncState("projects")?.cursor)
        store.close()
    }

    @Test
    fun failedIncrementalPageRollsBackBothEntityChangesAndOpaqueCursor() {
        val name = databaseName()
        val store = OutboxStore(context, databaseName = name)
        val baseline = SharedEntitySnapshot(
            "projects", "project-001", 1L, """{"name":"baseline"}""",
            "2026-12-13T00:00:00Z", 10L,
        )
        store.beginPagedSnapshot(
            "a".repeat(32), "2026-12-13T00:30:00Z", 10L, 1L, "b".repeat(32),
            "projects_cursor_10", "tasks_cursor_10", null, true,
            listOf(baseline), emptyList(),
        )
        val database = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TRIGGER reject_incremental_cache_write
               BEFORE INSERT ON shared_entity_cache
               BEGIN SELECT RAISE(ABORT, 'forced incremental page failure'); END""",
        )
        database.close()

        val update = SharedEntitySnapshot(
            "projects", "project-001", 2L, """{"name":"updated"}""",
            "2026-12-13T00:00:01Z", 11L,
        )
        assertThrows(SQLiteException::class.java) {
            store.applyOpaqueIncrementalPage(
                "projects", "projects_cursor_11", 11L, true, listOf(update), emptyList(),
            )
        }
        assertEquals("projects_cursor_10", store.domainSyncState("projects")?.cursor)
        assertEquals("baseline", JSONObject(store.cachedEntities("projects", 10).single().payloadJson).getString("name"))
        store.close()
        context.deleteDatabase(name)
    }

    @Test
    fun incrementalChangesForOneEntityAreAppliedInServerSequenceOrder() {
        val store = OutboxStore(context, databaseName = databaseName())
        val baseline = SharedEntitySnapshot(
            "tasks", "task-reused", 1L, """{"title":"baseline"}""",
            "2026-12-13T00:00:00Z", 10L,
        )
        store.beginPagedSnapshot(
            "a".repeat(32), "2026-12-13T00:30:00Z", 10L, 1L, "b".repeat(32),
            "projects_cursor_10", "tasks_cursor_10", null, true,
            listOf(baseline), emptyList(),
        )

        val upsert = SharedEntitySnapshot(
            "tasks", "task-reused", 2L, """{"title":"updated"}""",
            "2026-12-13T00:00:01Z", 11L,
        )
        val deletion = SharedEntityTombstone("tasks", "task-reused", 3L, 12L)
        store.applyOpaqueIncrementalPage(
            "tasks", "tasks_cursor_12", 12L, true, listOf(upsert), listOf(deletion),
        )
        assertTrue(store.cachedEntities().none { it.aggregateId == "task-reused" })
        assertEquals("task-reused", store.cachedTombstones().single().aggregateId)

        val laterDeletion = SharedEntityTombstone("tasks", "task-reused", 4L, 13L)
        val recreation = SharedEntitySnapshot(
            "tasks", "task-reused", 5L, """{"title":"recreated"}""",
            "2026-12-13T00:00:02Z", 14L,
        )
        store.applyOpaqueIncrementalPage(
            "tasks", "tasks_cursor_14", 14L, true, listOf(recreation), listOf(laterDeletion),
        )
        assertEquals("recreated", JSONObject(store.cachedEntities().single().payloadJson).getString("title"))
        assertTrue(store.cachedTombstones().isEmpty())
        store.close()
    }

    @Test
    fun pagedSnapshotStagingSurvivesRestartAndPromotesOnlyAfterFinalPage() {
        val name = databaseName()
        var store = OutboxStore(context, databaseName = name)
        val oldEntity = SharedEntitySnapshot(
            "tasks", "task-old", 1L, """{"title":"old"}""",
            "2026-12-13T00:00:00Z", 5L,
        )
        store.beginPagedSnapshot(
            "a".repeat(32), "2026-12-13T00:30:00Z", 5L, 1L, "b".repeat(32),
            "projects_cursor_5", "tasks_cursor_5", null, true,
            listOf(oldEntity), emptyList(),
        )

        val newEntity = SharedEntitySnapshot(
            "tasks", "task-new", 1L, """{"title":"new"}""",
            "2026-12-13T00:00:01Z", 8L,
        )
        val snapshotId = "c".repeat(32)
        store.beginPagedSnapshot(
            snapshotId, "2026-12-13T00:30:00Z", 8L, 1L, "b".repeat(32),
            "projects_cursor_8", "tasks_cursor_8", "page_cursor_1", false,
            listOf(newEntity), emptyList(),
        )
        assertEquals(listOf("task-old"), store.cachedEntities().map { it.aggregateId })
        assertEquals("page_cursor_1", store.pagedSnapshotState()?.nextCursor)
        store.close()

        // A process restart can resume from the persisted snapshot ID and cursor.
        store = OutboxStore(context, databaseName = name)
        assertEquals(snapshotId, store.pagedSnapshotState()?.snapshotId)
        assertEquals("page_cursor_1", store.pagedSnapshotState()?.nextCursor)
        val tombstone = SharedEntityTombstone("projects", "project-deleted", 1L, 8L)
        store.applyPagedSnapshotPage(
            snapshotId, null, true, emptyList(), listOf(tombstone),
        )

        assertNull(store.pagedSnapshotState())
        assertEquals(listOf("task-new"), store.cachedEntities().map { it.aggregateId })
        assertEquals(listOf("project-deleted"), store.cachedTombstones().map { it.aggregateId })
        assertEquals("projects_cursor_8", store.domainSyncState("projects")?.cursor)
        assertEquals("tasks_cursor_8", store.domainSyncState("tasks")?.cursor)
        store.close()
    }

    @Test
    fun failedPagedSnapshotPromotionRollsBackAndKeepsPreviousCacheAndCursors() {
        val name = databaseName()
        val store = OutboxStore(context, databaseName = name)
        val original = SharedEntitySnapshot(
            "tasks", "task-before", 1L, """{"title":"before"}""",
            "2026-12-13T00:00:00Z", 5L,
        )
        store.beginPagedSnapshot(
            "a".repeat(32), "2026-12-13T00:30:00Z", 5L, 1L, "b".repeat(32),
            "projects_cursor_5", "tasks_cursor_5", null, true,
            listOf(original), emptyList(),
        )
        val database = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TRIGGER reject_paged_snapshot_promotion
               BEFORE INSERT ON shared_entity_cache
               BEGIN SELECT RAISE(ABORT, 'forced paged snapshot promotion failure'); END""",
        )
        database.close()

        val replacement = SharedEntitySnapshot(
            "tasks", "task-after", 1L, """{"title":"after"}""",
            "2026-12-13T00:00:01Z", 8L,
        )
        assertThrows(SQLiteException::class.java) {
            store.beginPagedSnapshot(
                "c".repeat(32), "2026-12-13T00:30:00Z", 8L, 1L, "b".repeat(32),
                "projects_cursor_8", "tasks_cursor_8", null, true,
                listOf(replacement), emptyList(),
            )
        }

        assertEquals(listOf("task-before"), store.cachedEntities().map { it.aggregateId })
        assertEquals("projects_cursor_5", store.domainSyncState("projects")?.cursor)
        assertEquals("tasks_cursor_5", store.domainSyncState("tasks")?.cursor)
        assertNull(store.pagedSnapshotState())
        store.close()
    }

    @Test
    fun fullSnapshotAtomicallyReplacesEntitiesTombstonesAndCursor() {
        val store = OutboxStore(context, databaseName = databaseName())
        val oldEntity = SharedEntitySnapshot(
            "tasks", "task-old", 1L, """{"title":"old"}""", "2026-12-11T00:00:00Z", 1L,
        )
        val oldTombstone = SharedEntityTombstone("projects", "project-deleted", 2L, 2L)
        store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(oldEntity), listOf(oldTombstone), 2L))

        val replacement = SharedEntitySnapshot(
            "tasks", "task-current", 1L, """{"title":"current"}""", "2026-12-11T00:00:01Z", 3L,
        )
        store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(replacement), emptyList(), 3L))

        assertEquals(3L, store.syncCursor())
        assertEquals(listOf("task-current"), store.cachedEntities().map { it.aggregateId })
        assertTrue(store.cachedTombstones().isEmpty())
        store.close()
    }

    @Test
    fun staleFullSnapshotCannotRewindCommittedEntitiesTombstonesOrCursor() {
        val store = OutboxStore(context, databaseName = databaseName())
        val initial = SharedEntitySnapshot(
            "tasks", "task-current", 1L, """{"title":"initial"}""", "2026-12-11T00:00:00Z", 1L,
        )
        store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(initial), emptyList(), 1L))

        val latest = SharedEntitySnapshot(
            "tasks", "task-current", 2L, """{"title":"latest"}""", "2026-12-11T00:00:02Z", 3L,
        )
        val deletion = SharedEntityTombstone("projects", "project-deleted", 1L, 2L)
        store.applyIncrementalSyncBatch(IncrementalSyncBatch(listOf(latest), listOf(deletion), 3L))

        val staleEntity = SharedEntitySnapshot(
            "tasks", "task-stale", 1L, """{"title":"stale"}""", "2026-12-11T00:00:01Z", 1L,
        )
        val staleTombstone = SharedEntityTombstone("projects", "project-old-delete", 1L, 2L)
        assertThrows(IllegalArgumentException::class.java) {
            store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(staleEntity), listOf(staleTombstone), 2L))
        }

        assertEquals(3L, store.syncCursor())
        assertEquals(listOf("task-current"), store.cachedEntities().map { it.aggregateId })
        assertEquals("""{"title":"latest"}""", store.cachedEntities().single().payloadJson)
        assertEquals(listOf("project-deleted"), store.cachedTombstones().map { it.aggregateId })
        store.close()
    }

    @Test
    fun incrementalBatchAppliesTombstonesAndRejectsStaleCursorReplay() {
        val store = OutboxStore(context, databaseName = databaseName())
        val original = SharedEntitySnapshot(
            "tasks", "task-001", 1L, """{"title":"original"}""", "2026-12-11T00:00:00Z", 1L,
        )
        store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(original), emptyList(), 1L))

        val nextEntity = SharedEntitySnapshot(
            "projects", "project-001", 1L, """{"title":"project"}""", "2026-12-11T00:00:01Z", 2L,
        )
        val deletion = SharedEntityTombstone("tasks", "task-001", 2L, 3L)
        store.applyIncrementalSyncBatch(IncrementalSyncBatch(listOf(nextEntity), listOf(deletion), 3L))

        assertEquals(3L, store.syncCursor())
        assertTrue(store.cachedEntities().none { it.aggregateId == "task-001" })
        assertEquals(3L, store.cachedTombstones().single().syncSequence)

        assertThrows(IllegalArgumentException::class.java) {
            store.applyIncrementalSyncBatch(IncrementalSyncBatch(listOf(original), emptyList(), 4L))
        }
        assertEquals(3L, store.syncCursor())
        assertTrue(store.cachedEntities().none { it.aggregateId == "task-001" })
        store.close()
    }

    @Test
    fun failedFullSnapshotRollsBackCacheReplacementAndCursor() {
        val name = databaseName()
        val store = OutboxStore(context, databaseName = name)
        val original = SharedEntitySnapshot(
            "tasks", "task-before", 1L, """{"title":"before"}""", "2026-12-11T00:00:00Z", 1L,
        )
        store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(original), emptyList(), 1L))
        val database = context.openOrCreateDatabase(name, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TRIGGER reject_sync_cache_insert
               BEFORE INSERT ON shared_entity_cache
               BEGIN SELECT RAISE(ABORT, 'forced snapshot failure'); END""",
        )
        database.close()

        val replacement = SharedEntitySnapshot(
            "tasks", "task-after", 1L, """{"title":"after"}""", "2026-12-11T00:00:01Z", 2L,
        )
        assertThrows(SQLiteException::class.java) {
            store.applyFullSyncSnapshot(FullSyncSnapshot(listOf(replacement), emptyList(), 2L))
        }
        assertEquals(1L, store.syncCursor())
        assertEquals(listOf("task-before"), store.cachedEntities().map { it.aggregateId })
        store.close()
    }

}
