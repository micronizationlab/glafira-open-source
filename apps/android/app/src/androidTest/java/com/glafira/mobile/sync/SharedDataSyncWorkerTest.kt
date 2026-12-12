package com.glafira.mobile.sync

import android.content.Context
import android.database.sqlite.SQLiteException
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SharedDataSyncWorkerTest {
    private lateinit var context: Context
    private lateinit var store: OutboxStore
    private lateinit var databaseName: String

    private class FakeFeed : SharedChangeFeedTransport {
        val pages = mutableMapOf<Pair<String, String>, BridgeChangePage>()
        var snapshotResult: FullSyncSnapshot? = null
        var beforeSnapshot: (() -> Unit)? = null
        val resyncDomains = mutableSetOf<String>()

        override fun changes(domain: String, cursor: String): BridgeChangePage {
            if (domain in resyncDomains) throw ChangeFeedResyncRequired()
            return pages[domain to cursor] ?: throw AssertionError("unexpected cursor $domain/$cursor")
        }

        override fun snapshot(): FullSyncSnapshot {
            beforeSnapshot?.invoke()
            return snapshotResult ?: throw AssertionError("unexpected full snapshot request")
        }
    }

    @Before
    fun setUp() {
        context = InstrumentationRegistry.getInstrumentation().targetContext
        databaseName = "glafira-shared-sync-" + System.nanoTime() + ".db"
        store = OutboxStore(context, databaseName = databaseName)
    }

    @After
    fun tearDown() {
        store.close()
        context.deleteDatabase(databaseName)
    }

    @Test
    fun commitsOnlyCommonContiguousPrefixAcrossInterleavedDomainPages() {
        store.applyFullSyncSnapshot(
            FullSyncSnapshot(
                entities = emptyList(),
                tombstones = emptyList(),
                cursor = 1L,
                opaqueCursors = mapOf("projects" to "p1", "tasks" to "t1"),
            ),
        )
        val feed = FakeFeed().apply {
            pages["projects" to "p1"] = BridgeChangePage(
                items = listOf(
                    upsert("projects", "project-2", 2L, """{"name":"Two"}"""),
                    upsert("projects", "project-4", 4L, """{"name":"Four"}"""),
                ),
                nextCursor = "p4",
                windowWatermark = 4L,
                complete = true,
            )
            pages["tasks" to "t1"] = BridgeChangePage(
                items = listOf(delete("tasks", "task-3", 3L)),
                nextCursor = "t3",
                windowWatermark = 5L,
                complete = false,
            )
            pages["projects" to "p4"] = BridgeChangePage(
                items = emptyList(),
                nextCursor = "p5",
                windowWatermark = 5L,
                complete = true,
            )
            pages["tasks" to "t3"] = BridgeChangePage(
                items = listOf(delete("tasks", "task-5", 5L)),
                nextCursor = "t5",
                windowWatermark = 5L,
                complete = true,
            )
        }
        val worker = SharedDataSyncWorker(store, feed)

        val first = worker.runBatch()
        assertEquals(3L, store.syncCursor())
        assertEquals("p1", store.syncOpaqueCursor("projects"))
        assertEquals("t3", store.syncOpaqueCursor("tasks"))
        assertEquals(listOf("project-2"), store.cachedEntities().map { it.aggregateId })
        assertEquals(listOf("task-3"), store.cachedTombstones().map { it.aggregateId })
        assertEquals(1, first.deferred)

        val second = worker.runBatch()
        assertEquals(4L, store.syncCursor())
        assertEquals("p4", store.syncOpaqueCursor("projects"))
        assertEquals("t3", store.syncOpaqueCursor("tasks"))
        assertEquals(listOf("project-2", "project-4"), store.cachedEntities().map { it.aggregateId }.sorted())
        assertEquals(1, second.deferred)

        val third = worker.runBatch()
        assertEquals(5L, store.syncCursor())
        assertEquals("p5", store.syncOpaqueCursor("projects"))
        assertEquals("t5", store.syncOpaqueCursor("tasks"))
        assertEquals(listOf("task-3", "task-5"), store.cachedTombstones().map { it.aggregateId }.sorted())
        assertEquals(0, third.deferred)
    }

    @Test
    fun initialAndExpiredCursorPathsApplyAuthoritativeSnapshotAtomically() {
        val feed = FakeFeed().apply {
            snapshotResult = FullSyncSnapshot(
                entities = listOf(entity("projects", "project-initial", 0L)),
                tombstones = listOf(SharedEntityTombstone("tasks", "task-deleted", 2L, 0L)),
                cursor = 0L,
                opaqueCursors = mapOf("projects" to "p0", "tasks" to "t0"),
            )
        }
        val worker = SharedDataSyncWorker(store, feed)

        val initial = worker.runBatch()
        assertTrue(initial.snapshotApplied)
        assertEquals(0L, store.syncCursor())
        assertEquals("p0", store.syncOpaqueCursor("projects"))
        assertEquals("t0", store.syncOpaqueCursor("tasks"))
        assertEquals("project-initial", store.cachedEntities().single().aggregateId)
        assertEquals("task-deleted", store.cachedTombstones().single().aggregateId)

        store.applyIncrementalSyncBatch(
            IncrementalSyncBatch(
                entities = listOf(entity("projects", "project-later", 2L)),
                tombstones = emptyList(),
                nextCursor = 2L,
            ),
        )
        feed.resyncDomains += "projects"
        feed.snapshotResult = FullSyncSnapshot(
            entities = listOf(entity("projects", "project-restored", 3L)),
            tombstones = emptyList(),
            cursor = 3L,
            opaqueCursors = mapOf("projects" to "p3", "tasks" to "t3"),
        )

        val restored = worker.runBatch()
        assertTrue(restored.snapshotApplied)
        assertEquals(3L, store.syncCursor())
        assertEquals(listOf("project-restored"), store.cachedEntities().map { it.aggregateId })
        assertTrue(store.cachedTombstones().isEmpty())
        assertEquals("p3", store.syncOpaqueCursor("projects"))
        assertEquals("t3", store.syncOpaqueCursor("tasks"))
    }

    @Test
    fun restoredServerWatermarkBelowLocalCursorFallsBackToAuthoritativeSnapshot() {
        store.applyFullSyncSnapshot(
            FullSyncSnapshot(
                entities = listOf(entity("projects", "project-local", 5L)),
                tombstones = emptyList(),
                cursor = 5L,
                opaqueCursors = mapOf("projects" to "p1", "tasks" to "t1"),
            ),
        )
        val feed = FakeFeed().apply {
            pages["projects" to "p1"] = BridgeChangePage(
                items = emptyList(),
                nextCursor = "p2",
                windowWatermark = 2L,
                complete = true,
            )
            pages["tasks" to "t1"] = BridgeChangePage(
                items = emptyList(),
                nextCursor = "t2",
                windowWatermark = 2L,
                complete = true,
            )
            snapshotResult = FullSyncSnapshot(
                entities = listOf(entity("projects", "project-restored", 2L)),
                tombstones = emptyList(),
                cursor = 2L,
                opaqueCursors = mapOf("projects" to "p2", "tasks" to "t2"),
            )
        }

        val result = SharedDataSyncWorker(store, feed).runBatch()

        assertTrue(result.snapshotApplied)
        assertEquals(2L, store.syncCursor())
        assertEquals(listOf("project-restored"), store.cachedEntities().map { it.aggregateId })
    }

    @Test
    fun incrementalCacheAndOpaqueCursorCommitOrRollbackTogether() {
        store.applyFullSyncSnapshot(
            FullSyncSnapshot(
                entities = emptyList(),
                tombstones = emptyList(),
                cursor = 1L,
                opaqueCursors = mapOf("projects" to "p1", "tasks" to "t1"),
            ),
        )
        val database = context.openOrCreateDatabase(databaseName, Context.MODE_PRIVATE, null)
        database.execSQL(
            """CREATE TRIGGER reject_shared_entity_insert
               BEFORE INSERT ON shared_entity_cache
               BEGIN SELECT RAISE(ABORT, 'forced incremental failure'); END""",
        )
        database.close()

        try {
            store.applyIncrementalSyncBatch(
                IncrementalSyncBatch(
                    entities = listOf(entity("projects", "project-2", 2L)),
                    tombstones = emptyList(),
                    nextCursor = 2L,
                ),
                opaqueCursors = mapOf("projects" to "p2"),
            )
            throw AssertionError("expected the injected cache write failure")
        } catch (_: SQLiteException) {
            // Cache, numeric cursor and opaque cursor must roll back together.
        }

        assertEquals(1L, store.syncCursor())
        assertEquals("p1", store.syncOpaqueCursor("projects"))
        assertEquals("t1", store.syncOpaqueCursor("tasks"))
        assertTrue(store.cachedEntities().isEmpty())
    }

    @Test
    fun serverDirectedResyncCanRewindButDelayedSnapshotCannotOverwriteNewerLocalState() {
        store.applyFullSyncSnapshot(
            FullSyncSnapshot(
                entities = listOf(entity("projects", "project-before", 5L)),
                tombstones = emptyList(),
                cursor = 5L,
            ),
        )
        val feed = FakeFeed().apply {
            resyncDomains += "projects"
            snapshotResult = FullSyncSnapshot(
                entities = listOf(entity("projects", "project-restored", 3L)),
                tombstones = emptyList(),
                cursor = 3L,
                opaqueCursors = mapOf("projects" to "p3", "tasks" to "t3"),
            )
        }
        val worker = SharedDataSyncWorker(store, feed)

        worker.runBatch()
        assertEquals(3L, store.syncCursor())
        assertEquals(listOf("project-restored"), store.cachedEntities().map { it.aggregateId })

        store.applyFullSyncSnapshot(
            FullSyncSnapshot(
                entities = listOf(entity("projects", "project-newer", 5L)),
                tombstones = emptyList(),
                cursor = 5L,
            ),
        )
        feed.beforeSnapshot = {
            store.applyFullSyncSnapshot(
                FullSyncSnapshot(
                    entities = listOf(entity("projects", "project-concurrent", 6L)),
                    tombstones = emptyList(),
                    cursor = 6L,
                ),
            )
        }
        feed.snapshotResult = FullSyncSnapshot(
            entities = listOf(entity("projects", "project-stale-response", 4L)),
            tombstones = emptyList(),
            cursor = 4L,
            opaqueCursors = mapOf("projects" to "p4", "tasks" to "t4"),
        )
        try {
            worker.runBatch()
            throw AssertionError("a delayed resync snapshot must not overwrite newer local state")
        } catch (expected: IllegalArgumentException) {
            assertTrue(expected.message.orEmpty().contains("changed while the authoritative snapshot was in flight"))
        }
        assertEquals(6L, store.syncCursor())
        assertEquals(listOf("project-concurrent"), store.cachedEntities().map { it.aggregateId })
    }

    private fun upsert(domain: String, id: String, sequence: Long, payload: String) =
        BridgeChangeItem(
            sequence = sequence,
            entity = SharedEntitySnapshot(
                domain = domain,
                aggregateId = id,
                version = 1L,
                payloadJson = payload,
                updatedAt = "2026-12-12T00:00:00Z",
                syncSequence = sequence,
            ),
        )

    private fun delete(domain: String, id: String, sequence: Long) =
        BridgeChangeItem(
            sequence = sequence,
            tombstone = SharedEntityTombstone(
                domain = domain,
                aggregateId = id,
                version = 2L,
                syncSequence = sequence,
            ),
        )

    private fun entity(domain: String, id: String, sequence: Long) =
        SharedEntitySnapshot(
            domain = domain,
            aggregateId = id,
            version = 1L,
            payloadJson = if (domain == "projects") """{"name":"$id"}""" else """{"title":"$id"}""",
            updatedAt = "2026-12-12T00:00:00Z",
            syncSequence = sequence,
        )
}
