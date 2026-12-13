package com.glafira.mobile.sync

import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.DeviceSession
import org.json.JSONObject
import java.io.IOException
import java.time.Instant

/** Pull-side Bridge reconciliation. Cursors remain opaque; sequences only order local events. */
class BridgeSyncReconciler(
    private val transport: BridgeReadTransport,
    private val store: OutboxStore,
    private val now: () -> Instant = { Instant.now() },
    private val expectedPairingBinding: String? = null,
) {
    fun reconcile(session: DeviceSession) {
        val projects = store.domainSyncState(PROJECTS)
        val tasks = store.domainSyncState(TASKS)
        if (projects == null || tasks == null) {
            fullSnapshot(session)
            return
        }
        try {
            syncDomain(PROJECTS, projects.cursor, session)
            val currentTasks = store.domainSyncState(TASKS)
                ?: throw IOException("Task sync cursor disappeared during reconciliation")
            syncDomain(TASKS, currentTasks.cursor, session)
        } catch (error: BridgeHttpException) {
            if (error.statusCode != RESYNC_REQUIRED) throw error
            fullSnapshot(session)
        }
    }

    private fun syncDomain(domain: String, initialCursor: String, session: DeviceSession) {
        var cursor = initialCursor
        repeat(MAX_CHANGE_PAGES) {
            val path = "$CHANGE_PATH/$domain?limit=$CHANGE_PAGE_SIZE&cursor=$cursor"
            val page = parseChangePage(domain, transport.getJson(path, session))
            store.applyOpaqueIncrementalPage(
                domain, page.nextCursor, page.windowWatermark, page.complete,
                page.entities, page.tombstones, expectedPairingBinding,
            )
            if (page.complete) return
            if (page.nextCursor == cursor) throw IOException("Core Lite repeated an incomplete change cursor")
            cursor = page.nextCursor
        }
        throw IOException("Core Lite change feed exceeded the bounded page limit")
    }

    private fun fullSnapshot(session: DeviceSession) {
        val staged = store.pagedSnapshotState()
        if (staged != null) {
            val expiresAt = try { Instant.parse(staged.expiresAt) } catch (_: Exception) { null }
            if (expiresAt == null || !expiresAt.isAfter(now())) {
                store.discardPagedSnapshot(expectedPairingBinding)
            } else {
                try {
                    resumeSnapshot(staged, session)
                    return
                } catch (error: BridgeHttpException) {
                    if (error.statusCode != RESYNC_REQUIRED && error.statusCode != SNAPSHOT_NOT_FOUND) throw error
                    store.discardPagedSnapshot(expectedPairingBinding)
                }
            }
        }

        val firstPage = parseSnapshotPage(transport.postJson(SNAPSHOT_CREATE_PATH, session))
        store.beginPagedSnapshot(
            firstPage.snapshotId, firstPage.expiresAt, firstPage.watermarkSequence,
            firstPage.retainedFloorSequence, firstPage.feedGeneration,
            firstPage.projectsCursor, firstPage.tasksCursor, firstPage.nextCursor,
            firstPage.complete, firstPage.entities, firstPage.tombstones, expectedPairingBinding,
        )
        if (!firstPage.complete) {
            val state = store.pagedSnapshotState()
                ?: throw IOException("Core Lite snapshot staging metadata was not persisted")
            resumeSnapshot(state, session)
        }
    }

    private fun resumeSnapshot(state: PagedSnapshotState, session: DeviceSession) {
        var cursor = state.nextCursor
            ?: throw IOException("Incomplete Bridge snapshot has no continuation cursor")
        repeat(MAX_SNAPSHOT_PAGES) {
            val path = "$SNAPSHOT_PATH/${state.snapshotId}?limit=$SNAPSHOT_PAGE_SIZE&cursor=$cursor"
            val page = parseSnapshotPage(transport.getJson(path, session))
            requireSameSnapshot(state, page)
            store.applyPagedSnapshotPage(
                state.snapshotId, page.nextCursor, page.complete, page.entities, page.tombstones,
                expectedPairingBinding,
            )
            if (page.complete) return
            if (page.nextCursor == cursor) throw IOException("Core Lite repeated an incomplete snapshot cursor")
            cursor = page.nextCursor
                ?: throw IOException("Incomplete Bridge snapshot omitted its continuation cursor")
        }
        throw IOException("Core Lite snapshot exceeded the bounded page limit")
    }

    private fun requireSameSnapshot(state: PagedSnapshotState, page: SnapshotPage) {
        if (
            page.snapshotId != state.snapshotId ||
            page.expiresAt != state.expiresAt ||
            page.watermarkSequence != state.watermarkSequence ||
            page.retainedFloorSequence != state.retainedFloorSequence ||
            page.feedGeneration != state.feedGeneration ||
            page.projectsCursor != state.projectsCursor ||
            page.tasksCursor != state.tasksCursor
        ) {
            store.discardPagedSnapshot(expectedPairingBinding)
            throw IOException("Core Lite changed immutable Bridge snapshot metadata")
        }
    }

    private fun parseChangePage(domain: String, json: String): ChangePage {
        val root = JSONObject(json)
        val items = root.optJSONArray("items") ?: throw IOException("Core Lite change page omitted items")
        if (items.length() > CHANGE_PAGE_SIZE) throw IOException("Core Lite change page exceeded its record limit")
        val entities = ArrayList<SharedEntitySnapshot>()
        val tombstones = ArrayList<SharedEntityTombstone>()
        for (index in 0 until items.length()) {
            val item = items.optJSONObject(index) ?: throw IOException("Core Lite returned an invalid change record")
            if (item.optString("domain") != domain) throw IOException("Core Lite returned a change for another domain")
            val sequence = item.optLong("sequence", 0L)
            val id = item.optString("id")
            val version = item.optLong("version", 0L)
            if (sequence < 1L || !IDENTIFIER_PATTERN.matches(id) || version < 1L) {
                throw IOException("Core Lite returned invalid change identity metadata")
            }
            when (item.optString("type")) {
                "upsert" -> {
                    val createdAt = item.optString("created_at")
                    val updatedAt = item.optString("updated_at")
                    if (createdAt.isBlank() || updatedAt.isBlank()) throw IOException("Core Lite returned an incomplete entity change")
                    val payload = JSONObject(item.toString()).apply {
                        remove("sequence")
                        remove("domain")
                        remove("type")
                    }
                    entities += SharedEntitySnapshot(domain, id, version, payload.toString(), updatedAt, sequence)
                }
                "delete" -> {
                    if (item.optString("deleted_at").isBlank()) throw IOException("Core Lite returned an incomplete tombstone change")
                    tombstones += SharedEntityTombstone(domain, id, version, sequence)
                }
                else -> throw IOException("Core Lite returned an unsupported change type")
            }
        }
        val nextCursor = root.optString("next_cursor")
        if (!CURSOR_PATTERN.matches(nextCursor)) throw IOException("Core Lite returned an invalid change cursor")
        val watermark = root.optLong("window_watermark", -1L)
        val retainedFloor = root.optLong("retained_floor_sequence", 0L)
        if (watermark < 0L || retainedFloor < 1L) throw IOException("Core Lite returned invalid change-feed watermark metadata")
        val complete = root.opt("complete") as? Boolean
            ?: throw IOException("Core Lite change page omitted its completion state")
        return ChangePage(entities, tombstones, nextCursor, watermark, complete)
    }

    private fun parseSnapshotPage(json: String): SnapshotPage {
        val root = JSONObject(json)
        val snapshotId = root.optString("snapshot_id")
        val expiresAt = root.optString("expires_at")
        val watermark = root.optLong("watermark_sequence", -1L)
        val retainedFloor = root.optLong("retained_floor_sequence", 0L)
        val generation = root.optString("feed_generation")
        if (!SNAPSHOT_ID_PATTERN.matches(snapshotId) || !FEED_GENERATION_PATTERN.matches(generation) ||
            watermark < 0L || retainedFloor < 1L
        ) throw IOException("Core Lite returned invalid snapshot metadata")
        try { Instant.parse(expiresAt) } catch (_: Exception) { throw IOException("Core Lite returned an invalid snapshot expiry") }
        val cursors = root.optJSONObject("cursors") ?: throw IOException("Core Lite snapshot omitted change-feed cursors")
        val projectsCursor = cursors.optString(PROJECTS)
        val tasksCursor = cursors.optString(TASKS)
        if (!CURSOR_PATTERN.matches(projectsCursor) || !CURSOR_PATTERN.matches(tasksCursor)) {
            throw IOException("Core Lite returned invalid snapshot change cursors")
        }
        val items = root.optJSONArray("items") ?: throw IOException("Core Lite snapshot omitted its items")
        if (items.length() > SNAPSHOT_PAGE_SIZE) throw IOException("Core Lite snapshot page exceeded its record limit")
        val entities = ArrayList<SharedEntitySnapshot>()
        val tombstones = ArrayList<SharedEntityTombstone>()
        for (index in 0 until items.length()) {
            val wrapper = items.optJSONObject(index) ?: throw IOException("Core Lite returned an invalid snapshot item")
            val domain = wrapper.optString("domain")
            if (domain != PROJECTS && domain != TASKS) throw IOException("Core Lite snapshot contains an unsupported domain")
            val data = wrapper.optJSONObject("data") ?: throw IOException("Core Lite snapshot item omitted its data")
            val id = data.optString("id")
            val version = data.optLong("version", 0L)
            if (!IDENTIFIER_PATTERN.matches(id) || version < 1L) throw IOException("Core Lite snapshot contains invalid entity identity metadata")
            when (wrapper.optString("kind")) {
                "entity" -> {
                    val updatedAt = data.optString("updated_at")
                    if (data.optString("created_at").isBlank() || updatedAt.isBlank()) {
                        throw IOException("Core Lite snapshot entity is incomplete")
                    }
                    entities += SharedEntitySnapshot(domain, id, version, data.toString(), updatedAt, watermark)
                }
                "tombstone" -> {
                    if (data.optString("domain") != domain || data.optString("deleted_at").isBlank()) {
                        throw IOException("Core Lite snapshot tombstone is incomplete")
                    }
                    tombstones += SharedEntityTombstone(domain, id, version, watermark)
                }
                else -> throw IOException("Core Lite snapshot contains an unsupported item kind")
            }
        }
        val nextCursor = when (val value = root.opt("next_cursor")) {
            JSONObject.NULL -> null
            is String -> value.takeIf { CURSOR_PATTERN.matches(it) }
                ?: throw IOException("Core Lite returned an invalid snapshot cursor")
            else -> throw IOException("Core Lite returned an invalid snapshot cursor")
        }
        val complete = root.opt("complete") as? Boolean
            ?: throw IOException("Core Lite snapshot omitted its completion state")
        if (complete != (nextCursor == null)) throw IOException("Core Lite snapshot cursor does not match completion state")
        return SnapshotPage(
            snapshotId, expiresAt, watermark, retainedFloor, generation,
            projectsCursor, tasksCursor, nextCursor, complete, entities, tombstones,
        )
    }

    private data class ChangePage(
        val entities: List<SharedEntitySnapshot>,
        val tombstones: List<SharedEntityTombstone>,
        val nextCursor: String,
        val windowWatermark: Long,
        val complete: Boolean,
    )

    private data class SnapshotPage(
        val snapshotId: String,
        val expiresAt: String,
        val watermarkSequence: Long,
        val retainedFloorSequence: Long,
        val feedGeneration: String,
        val projectsCursor: String,
        val tasksCursor: String,
        val nextCursor: String?,
        val complete: Boolean,
        val entities: List<SharedEntitySnapshot>,
        val tombstones: List<SharedEntityTombstone>,
    )

    companion object {
        private const val PROJECTS = "projects"
        private const val TASKS = "tasks"
        private const val CHANGE_PATH = "/bridge/v1/changes"
        private const val SNAPSHOT_PATH = "/bridge/v1/snapshots"
        private const val SNAPSHOT_CREATE_PATH = "$SNAPSHOT_PATH?limit=250"
        private const val CHANGE_PAGE_SIZE = 32
        private const val SNAPSHOT_PAGE_SIZE = 250
        private const val MAX_CHANGE_PAGES = 256
        private const val MAX_SNAPSHOT_PAGES = 256
        private const val RESYNC_REQUIRED = 410
        private const val SNAPSHOT_NOT_FOUND = 404
        private val IDENTIFIER_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
        private val CURSOR_PATTERN = Regex("^[A-Za-z0-9_-]{1,512}$")
        private val SNAPSHOT_ID_PATTERN = Regex("^[0-9a-f]{32}$")
        private val FEED_GENERATION_PATTERN = Regex("^[0-9a-f]{32}$")
    }
}
