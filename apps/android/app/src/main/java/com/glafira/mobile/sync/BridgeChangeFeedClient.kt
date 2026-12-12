package com.glafira.mobile.sync

import com.glafira.mobile.bridge.BridgeTlsPinning
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.URL
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLException

/** Read-only transport for the existing Core Lite Bridge change-feed contract. */
interface SharedChangeFeedTransport {
    fun changes(domain: String, cursor: String): BridgeChangePage
    fun snapshot(): FullSyncSnapshot
}

data class BridgeChangePage(
    val items: List<BridgeChangeItem>,
    val nextCursor: String,
    val windowWatermark: Long,
    val complete: Boolean,
)

data class BridgeChangeItem(
    val sequence: Long,
    val entity: SharedEntitySnapshot? = null,
    val tombstone: SharedEntityTombstone? = null,
) {
    init {
        require(sequence > 0L)
        require((entity == null) xor (tombstone == null))
        require(entity?.syncSequence == null || entity.syncSequence == sequence)
        require(tombstone?.syncSequence == null || tombstone.syncSequence == sequence)
    }
}

class ChangeFeedResyncRequired : Exception("Core Lite requires an authoritative shared-data snapshot")

class ChangeFeedTransportException(
    message: String,
    val httpStatus: Int? = null,
    val retryable: Boolean = false,
    cause: Throwable? = null,
) : Exception(message, cause)

/**
 * TLS-pinned, bearer-authenticated GET-only client. The server remains authoritative
 * for owner/device/shared-read grant checks on every request.
 */
class BridgeChangeFeedClient(
    private val endpoint: String,
    private val certificateSha256: String,
    private val accessTokenProvider: DeviceSessionTokenProvider,
    private val connectionFactory: (URL) -> HttpsURLConnection = { url ->
        url.openConnection() as HttpsURLConnection
    },
) : SharedChangeFeedTransport {
    init {
        val parsed = URL(endpoint)
        require(parsed.protocol == "https" && parsed.host.isNotBlank()) {
            "Bridge endpoint must be an HTTPS URL"
        }
        require(parsed.userInfo == null && parsed.query == null && parsed.ref == null) {
            "Bridge endpoint must not contain credentials, query or fragment"
        }
        BridgeTlsPinning.parseSha256Fingerprint(certificateSha256)
    }

    override fun changes(domain: String, cursor: String): BridgeChangePage {
        require(domain == "projects" || domain == "tasks") { "unsupported shared change domain" }
        require(cursor.isNotBlank() && cursor.length <= MAX_CURSOR_CHARS) { "invalid opaque change cursor" }
        val encoded = URLEncoder.encode(cursor, StandardCharsets.UTF_8.name())
        val json = get("$CHANGES_PATH/$domain?limit=$PAGE_SIZE&cursor=$encoded")
        return try {
            val items = json.getJSONArray("items").toChangeItems(domain)
            val nextCursor = json.getString("next_cursor")
            val watermark = json.getLong("window_watermark")
            val complete = json.getBoolean("complete")
            require(nextCursor.isNotBlank() && nextCursor.length <= MAX_CURSOR_CHARS)
            require(watermark >= 0L)
            require(items.zipWithNext().all { (left, right) -> left.sequence < right.sequence }) {
                "Core Lite change page is not strictly ordered"
            }
            require(items.all { it.sequence <= watermark }) {
                "Core Lite change page exceeds its declared watermark"
            }
            if (!complete) require(items.isNotEmpty()) {
                "incomplete Core Lite change page must contain an event"
            }
            BridgeChangePage(items, nextCursor, watermark, complete)
        } catch (error: ChangeFeedTransportException) {
            throw error
        } catch (error: Exception) {
            throw ChangeFeedTransportException("Core Lite returned an invalid change page", cause = error)
        }
    }

    override fun snapshot(): FullSyncSnapshot {
        val json = get(SNAPSHOT_PATH)
        return try {
            val watermark = json.getLong("watermark_sequence")
            require(watermark >= 0L)
            val entities = buildList {
                json.getJSONArray("projects").addSnapshotEntities("projects", watermark, this)
                json.getJSONArray("tasks").addSnapshotEntities("tasks", watermark, this)
            }
            val tombstones = json.getJSONArray("tombstones").toTombstones(watermark)
            val cursorObject = json.getJSONObject("cursors")
            val cursors = mapOf(
                "projects" to cursorObject.getString("projects"),
                "tasks" to cursorObject.getString("tasks"),
            )
            require(cursors.values.all { it.isNotBlank() && it.length <= MAX_CURSOR_CHARS })
            FullSyncSnapshot(entities, tombstones, watermark, cursors)
        } catch (error: ChangeFeedTransportException) {
            throw error
        } catch (error: Exception) {
            throw ChangeFeedTransportException("Core Lite returned an invalid full snapshot", cause = error)
        }
    }

    private fun get(path: String): JSONObject {
        val token = accessTokenProvider.accessToken()
        require(token.isNotBlank() && !token.any(Char::isWhitespace)) {
            "A valid device session token is required"
        }
        var connection: HttpsURLConnection? = null
        try {
            val active = connectionFactory(URL(endpoint.trimEnd('/') + path))
            connection = active
            BridgeTlsPinning.configure(active, certificateSha256)
            active.requestMethod = "GET"
            active.connectTimeout = CONNECT_TIMEOUT_MILLIS
            active.readTimeout = READ_TIMEOUT_MILLIS
            active.useCaches = false
            active.instanceFollowRedirects = false
            active.setRequestProperty("Accept", "application/json")
            active.setRequestProperty("Authorization", "Bearer $token")
            active.setRequestProperty("Cache-Control", "no-store")
            val status = active.responseCode
            if (status == 410 && active.getHeaderField("X-GLAFIRA-Resync").equals("required", ignoreCase = true)) {
                active.errorStream?.close()
                throw ChangeFeedResyncRequired()
            }
            if (status == 400 && path.startsWith("$CHANGES_PATH/")) {
                // A persisted opaque cursor can become malformed after local corruption.
                // A bounded authoritative snapshot is the only safe recovery.
                active.errorStream?.close()
                throw ChangeFeedResyncRequired()
            }
            val stream = if (status in 200..299) active.inputStream else active.errorStream
            val response = stream?.use { readBounded(it, MAX_RESPONSE_BYTES) } ?: ByteArray(0)
            if (status !in 200..299) {
                response.fill(0)
                throw ChangeFeedTransportException(
                    "Core Lite shared-data request failed (HTTP $status)",
                    httpStatus = status,
                    retryable = status == 408 || status == 429 || status >= 500,
                )
            }
            return try {
                JSONObject(String(response, StandardCharsets.UTF_8))
            } catch (error: Exception) {
                throw ChangeFeedTransportException("Core Lite returned invalid JSON", cause = error)
            } finally {
                response.fill(0)
            }
        } catch (error: ChangeFeedResyncRequired) {
            throw error
        } catch (error: ChangeFeedTransportException) {
            if (error.httpStatus == 401 || error.httpStatus == 403) {
                try {
                    accessTokenProvider.invalidate()
                } catch (_: Exception) {
                    // Preserve the authoritative HTTP failure.
                }
            }
            throw error
        } catch (error: SSLException) {
            throw ChangeFeedTransportException("Core Lite TLS identity verification failed", cause = error)
        } catch (error: IOException) {
            throw ChangeFeedTransportException("Unable to reach Core Lite securely", retryable = true, cause = error)
        } catch (error: Exception) {
            throw ChangeFeedTransportException("Core Lite shared-data request could not be completed", cause = error)
        } finally {
            connection?.disconnect()
        }
    }

    private fun readBounded(input: java.io.InputStream, limit: Int): ByteArray {
        val output = ByteArrayOutputStream()
        val buffer = ByteArray(4096)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            if (output.size() + count > limit) {
                throw ChangeFeedTransportException("Core Lite response exceeded the size limit")
            }
            output.write(buffer, 0, count)
        }
        return output.toByteArray()
    }

    private fun JSONArray.toChangeItems(domain: String): List<BridgeChangeItem> = buildList {
        for (index in 0 until length()) {
            val item = getJSONObject(index)
            require(item.getString("domain") == domain) { "Core Lite change item belongs to a different domain" }
            val sequence = item.getLong("sequence")
            when (item.getString("type")) {
                "upsert" -> {
                    val payload = JSONObject()
                    val allowed = if (domain == "projects") PROJECT_FIELDS else TASK_FIELDS
                    allowed.forEach { key -> if (item.has(key)) payload.put(key, item.get(key)) }
                    add(
                        BridgeChangeItem(
                            sequence = sequence,
                            entity = SharedEntitySnapshot(
                                domain = domain,
                                aggregateId = item.getString("id"),
                                version = item.getLong("version"),
                                payloadJson = payload.toString(),
                                updatedAt = item.getString("updated_at"),
                                syncSequence = sequence,
                            ),
                        ),
                    )
                }
                "delete" -> add(
                    BridgeChangeItem(
                        sequence = sequence,
                        tombstone = SharedEntityTombstone(
                            domain = domain,
                            aggregateId = item.getString("id"),
                            version = item.getLong("version"),
                            syncSequence = sequence,
                        ),
                    ),
                )
                else -> throw IllegalArgumentException("unknown shared change type")
            }
        }
    }

    private fun JSONArray.addSnapshotEntities(
        domain: String,
        watermark: Long,
        target: MutableList<SharedEntitySnapshot>,
    ) {
        for (index in 0 until length()) {
            val item = getJSONObject(index)
            val payload = JSONObject()
            val allowed = if (domain == "projects") PROJECT_FIELDS else TASK_FIELDS
            allowed.forEach { key -> if (item.has(key)) payload.put(key, item.get(key)) }
            target += SharedEntitySnapshot(
                domain = domain,
                aggregateId = item.getString("id"),
                version = item.getLong("version"),
                payloadJson = payload.toString(),
                updatedAt = item.getString("updated_at"),
                syncSequence = watermark,
            )
        }
    }

    private fun JSONArray.toTombstones(watermark: Long): List<SharedEntityTombstone> = buildList {
        for (index in 0 until length()) {
            val item = getJSONObject(index)
            add(
                SharedEntityTombstone(
                    domain = item.getString("domain"),
                    aggregateId = item.getString("id"),
                    version = item.getLong("version"),
                    syncSequence = watermark,
                ),
            )
        }
    }

    companion object {
        private const val CHANGES_PATH = "/bridge/v1/changes"
        private const val SNAPSHOT_PATH = "/bridge/v1/snapshot"
        private const val PAGE_SIZE = 100
        private const val MAX_CURSOR_CHARS = 512
        private const val CONNECT_TIMEOUT_MILLIS = 5000
        private const val READ_TIMEOUT_MILLIS = 8000
        private const val MAX_RESPONSE_BYTES = 4 * 1024 * 1024 + 64 * 1024
        private val PROJECT_FIELDS = listOf("name", "description")
        private val TASK_FIELDS = listOf("title", "description", "project_id", "status", "due_at", "labels")
    }
}

/**
 * Pulls both domain feeds while committing only the common contiguous sequence
 * prefix. This prevents a faster domain cursor from skipping interleaved events
 * belonging to the slower domain.
 */
class SharedDataSyncWorker(
    private val store: OutboxStore,
    private val transport: SharedChangeFeedTransport,
) {
    fun runBatch(): SharedDataSyncSummary {
        val projectsCursor = store.syncOpaqueCursor("projects")
        val tasksCursor = store.syncOpaqueCursor("tasks")
        if (projectsCursor == null || tasksCursor == null) {
            return applySnapshot()
        }

        val projects = try {
            transport.changes("projects", projectsCursor)
        } catch (_: ChangeFeedResyncRequired) {
            return applySnapshot()
        }
        val tasks = try {
            transport.changes("tasks", tasksCursor)
        } catch (_: ChangeFeedResyncRequired) {
            return applySnapshot()
        }

        val projectsProgress = progress(projects)
        val tasksProgress = progress(tasks)
        val nextCursor = minOf(projectsProgress, tasksProgress)
        val currentCursor = store.syncCursor()
        if (nextCursor < currentCursor) {
            // A restored Core database can have a lower watermark even when an
            // old completed cursor does not itself trigger HTTP 410.
            return applySnapshot()
        }

        val events = (projects.items + tasks.items)
            .filter { it.sequence > currentCursor && it.sequence <= nextCursor }
            .sortedBy { it.sequence }
        val entities = events.mapNotNull { it.entity }
        val tombstones = events.mapNotNull { it.tombstone }
        val opaqueCursors = buildMap {
            if (projectsProgress == nextCursor) put("projects", projects.nextCursor)
            if (tasksProgress == nextCursor) put("tasks", tasks.nextCursor)
        }
        store.applyIncrementalSyncBatch(
            IncrementalSyncBatch(entities, tombstones, nextCursor),
            opaqueCursors,
        )

        val complete = projects.complete && tasks.complete && projectsProgress == tasksProgress
        return SharedDataSyncSummary(appliedChanges = events.size, deferred = if (complete) 0 else 1)
    }

    private fun applySnapshot(): SharedDataSyncSummary {
        val expectedCursor = store.syncCursor()
        val snapshot = transport.snapshot()
        store.applyAuthoritativeResyncSnapshot(snapshot, expectedCursor)
        return SharedDataSyncSummary(appliedChanges = 0, deferred = 0, snapshotApplied = true)
    }

    private fun progress(page: BridgeChangePage): Long {
        if (page.complete) return page.windowWatermark
        return page.items.lastOrNull()?.sequence
            ?: throw ChangeFeedTransportException("incomplete change page contains no events")
    }
}

data class SharedDataSyncSummary(
    val appliedChanges: Int,
    val deferred: Int,
    val snapshotApplied: Boolean = false,
)
