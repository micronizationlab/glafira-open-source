package com.glafira.mobile.projects

import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.DeviceIdentityException
import com.glafira.mobile.bridge.DeviceSession
import com.glafira.mobile.sync.BridgeSyncReconciler
import com.glafira.mobile.sync.OutboxStore
import org.json.JSONObject
import java.io.IOException
import java.time.Instant

enum class SharedReadFreshness {
    CURRENT,
    STALE,
    OFFLINE,
    ACCESS_DENIED,
    SESSION_EXPIRED,
    NOT_PAIRED,
    ERROR,
}

data class SharedProject(
    val id: String,
    val version: Long,
    val name: String,
    val description: String?,
)

data class SharedTask(
    val id: String,
    val version: Long,
    val title: String,
    val description: String?,
    val status: String?,
    val projectId: String?,
    val dueAt: String?,
    val labels: List<String>,
)

data class SharedReadSnapshot(
    val projects: List<SharedProject> = emptyList(),
    val tasks: List<SharedTask> = emptyList(),
    val freshness: SharedReadFreshness = SharedReadFreshness.OFFLINE,
    val message: String = "Core Lite has not been contacted",
)

interface SharedReadParser {
    fun parseProjects(json: String): List<SharedProject>
    fun parseTasks(json: String): List<SharedTask>
    fun parseProject(json: String): SharedProject
    fun parseTask(json: String): SharedTask
    fun parseNextCursor(json: String): String?
}

class AndroidJsonSharedReadParser : SharedReadParser {
    override fun parseProjects(json: String): List<SharedProject> {
        val items = JSONObject(json).optJSONArray("items")
            ?: throw IOException("Core Lite project response is invalid")
        return (0 until items.length()).map { parseProject(items.getJSONObject(it)) }
    }

    override fun parseTasks(json: String): List<SharedTask> {
        val items = JSONObject(json).optJSONArray("items")
            ?: throw IOException("Core Lite task response is invalid")
        return (0 until items.length()).map { parseTask(items.getJSONObject(it)) }
    }

    override fun parseProject(json: String): SharedProject = parseProject(JSONObject(json))

    override fun parseTask(json: String): SharedTask = parseTask(JSONObject(json))

    override fun parseNextCursor(json: String): String? {
        val value = JSONObject(json)
        if (!value.has("next_cursor")) {
            throw IOException("Core Lite page omitted its continuation cursor")
        }
        return when (val cursor = value.get("next_cursor")) {
            JSONObject.NULL -> null
            is String -> cursor.takeIf { CURSOR_PATTERN.matches(it) }
                ?: throw IOException("Core Lite returned an invalid page cursor")
            else -> throw IOException("Core Lite returned an invalid page cursor")
        }
    }

    private fun parseProject(value: JSONObject): SharedProject {
        val id = value.optString("id")
        val name = value.optString("name")
        val version = value.optLong("version", 0)
        require(IDENTIFIER_PATTERN.matches(id) && name.isNotBlank() && version >= 1L) {
            "Core Lite returned an invalid project"
        }
        return SharedProject(
            id = id,
            version = version,
            name = name,
            description = value.optString("description").takeIf { it.isNotBlank() },
        )
    }

    private fun parseTask(value: JSONObject): SharedTask {
        val id = value.optString("id")
        val title = value.optString("title")
        val version = value.optLong("version", 0)
        require(IDENTIFIER_PATTERN.matches(id) && title.isNotBlank() && version >= 1L) {
            "Core Lite returned an invalid task"
        }
        val rawLabels = value.optJSONArray("labels")
        val labels = if (rawLabels == null) emptyList() else {
            (0 until rawLabels.length()).map { rawLabels.optString(it) }.filter { it.isNotBlank() }
        }
        return SharedTask(
            id = id,
            version = version,
            title = title,
            description = value.optString("description").takeIf { it.isNotBlank() },
            status = value.optString("status").takeIf { it.isNotBlank() },
            projectId = value.optString("project_id").takeIf { it.isNotBlank() },
            dueAt = value.optString("due_at").takeIf { it.isNotBlank() },
            labels = labels,
        )
    }

    companion object {
        private val IDENTIFIER_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
        private val CURSOR_PATTERN = Regex("^[A-Za-z0-9_-]{1,512}$")
    }
}

class SharedReadClient(
    private val isPaired: () -> Boolean,
    private val transport: BridgeReadTransport,
    private val parser: SharedReadParser = AndroidJsonSharedReadParser(),
    private val now: () -> Instant = { Instant.now() },
    private val syncStore: OutboxStore? = null,
) {
    @Volatile
    private var session: DeviceSession? = null

    @Volatile
    private var currentSnapshot = SharedReadSnapshot()

    // A denied grant is cached until an explicit user refresh asks for a new session.
    // Automatic/lifecycle refreshes therefore cannot exhaust the server's session quota.
    private var ownerGrantDenied = false

    @Synchronized
    fun snapshot(): SharedReadSnapshot = currentSnapshot

    @Synchronized
    fun refresh(forceSessionRenewal: Boolean = false): SharedReadSnapshot {
        if (forceSessionRenewal && ownerGrantDenied) {
            session = null
            ownerGrantDenied = false
        }

        val paired = try {
            isPaired()
        } catch (_: Exception) {
            session = null
            currentSnapshot = SharedReadSnapshot(
                freshness = SharedReadFreshness.ERROR,
                message = "Saved Bridge connection metadata is invalid; scan the owner QR again",
            )
            return currentSnapshot
        }
        if (!paired) {
            session = null
            ownerGrantDenied = false
            currentSnapshot = SharedReadSnapshot(
                freshness = SharedReadFreshness.NOT_PAIRED,
                message = "Connect this Android device to Windows Mother first",
            )
            return currentSnapshot
        }
        if (ownerGrantDenied) return currentSnapshot
        return try {
            val pairingIdentity = transport.pairingIdentity()
            val bindingChanged = pairingIdentity?.let { syncStore?.ensureSharedCacheBinding(it) } == true
            if (bindingChanged) {
                currentSnapshot = SharedReadSnapshot(
                    freshness = SharedReadFreshness.OFFLINE,
                    message = "Bridge pairing changed; previous shared cache was cleared",
                )
            }
            if (syncStore != null && currentSnapshot.projects.isEmpty() && currentSnapshot.tasks.isEmpty()) {
                currentSnapshot = cachedSnapshot(
                    SharedReadFreshness.OFFLINE,
                    "Cached shared data; refresh to verify the current Core Lite state",
                )
            }
            val activeSession = validSession()
            if (READ_SCOPE !in activeSession.scopes) {
                ownerGrantDenied = true
                accessDeniedSnapshot()
            } else {
                refreshFromCore(activeSession, "Updated directly from Core Lite")
            }
        } catch (error: BridgeHttpException) {
            when {
                error.statusCode == 401 -> handleExpiredSession()
                error.statusCode == 403 -> {
                    ownerGrantDenied = true
                    accessDeniedSnapshot()
                }
                error.statusCode == 409 && error.pairingChanged -> handlePairingChanged()
                error.statusCode == 409 -> {
                    session = null
                    staleOrOffline("Bridge session challenge changed; retry the secure connection")
                }
                error.statusCode == 0 || error.statusCode >= 500 ->
                    staleOrOffline("Core Lite is unavailable; cached data is not current")
                else -> staleOrOffline(error.message ?: "Core Lite read failed")
            }
        } catch (error: DeviceIdentityException) {
            session = null
            currentSnapshot = currentSnapshot.copy(
                freshness = SharedReadFreshness.SESSION_EXPIRED,
                message = "Device identity needs owner-authorized re-enrollment",
            )
            currentSnapshot
        } catch (error: IOException) {
            staleOrOffline("Core Lite is unavailable; cached data is not current")
        } catch (error: Exception) {
            staleOrOffline(error.message ?: "Unable to read shared data")
        }
    }

    @Synchronized
    fun projectDetail(projectId: String): SharedProject {
        require(IDENTIFIER_PATTERN.matches(projectId)) { "Project identifier is invalid" }
        return try {
            val activeSession = validReadSession()
            parser.parseProject(
                transport.getJson("/bridge/v1/projects/$projectId", activeSession)
            )
        } catch (error: Exception) {
            recordDetailFailure(error)
            throw error
        }
    }

    @Synchronized
    fun taskDetail(taskId: String): SharedTask {
        require(IDENTIFIER_PATTERN.matches(taskId)) { "Task identifier is invalid" }
        return try {
            val activeSession = validReadSession()
            parser.parseTask(
                transport.getJson("/bridge/v1/tasks/$taskId", activeSession)
            )
        } catch (error: Exception) {
            recordDetailFailure(error)
            throw error
        }
    }

    @Synchronized
    fun recordDetailFailure(error: Exception) {
        when (error) {
            is BridgeHttpException -> when {
                error.statusCode == 401 -> {
                    session = null
                    currentSnapshot = currentSnapshot.copy(
                        freshness = SharedReadFreshness.SESSION_EXPIRED,
                        message = "Device session expired; refresh shared data",
                    )
                }
                error.statusCode == 403 -> {
                    ownerGrantDenied = true
                    accessDeniedSnapshot()
                }
                error.statusCode == 404 ->
                    staleOrOffline("A shared item was removed or changed; refresh from Core Lite")
                error.statusCode == 409 && error.pairingChanged -> handlePairingChanged()
                error.statusCode == 409 -> {
                    session = null
                    staleOrOffline("Bridge session challenge changed; refresh shared data")
                }
                else -> staleOrOffline("Unable to verify the shared item; refresh from Core Lite")
            }
            is DeviceIdentityException -> {
                session = null
                currentSnapshot = currentSnapshot.copy(
                    freshness = SharedReadFreshness.SESSION_EXPIRED,
                    message = "Device identity needs owner-authorized re-enrollment",
                )
            }
            else -> staleOrOffline("Unable to verify the shared item; cached data is not current")
        }
    }

    private fun validReadSession(): DeviceSession {
        if (ownerGrantDenied) {
            throw BridgeHttpException(403, "Owner approval is required for project and task access")
        }
        val activeSession = validSession()
        if (READ_SCOPE !in activeSession.scopes) {
            ownerGrantDenied = true
            accessDeniedSnapshot()
            throw BridgeHttpException(403, "Owner approval is required for project and task access")
        }
        return activeSession
    }

    private fun refreshFromCore(activeSession: DeviceSession, message: String): SharedReadSnapshot {
        val store = syncStore
        if (store == null) {
            currentSnapshot = SharedReadSnapshot(
                projects = readProjects(activeSession),
                tasks = readTasks(activeSession),
                freshness = SharedReadFreshness.CURRENT,
                message = message,
            )
            return currentSnapshot
        }
        val pairingBeforeSync = transport.pairingIdentity()
        if (pairingBeforeSync != null) store.ensureSharedCacheBinding(pairingBeforeSync)
        BridgeSyncReconciler(transport, store, now, pairingBeforeSync).reconcile(activeSession)
        val pairingAfterSync = transport.pairingIdentity()
        if (pairingBeforeSync != pairingAfterSync) {
            if (pairingAfterSync == null) store.clearSharedCacheBinding()
            else store.ensureSharedCacheBinding(pairingAfterSync)
            session = null
            currentSnapshot = SharedReadSnapshot(
                freshness = SharedReadFreshness.OFFLINE,
                message = "Bridge pairing changed during synchronization; previous shared cache was cleared",
            )
            return currentSnapshot
        }
        currentSnapshot = SharedReadSnapshot(
            projects = store.cachedEntities(PROJECTS_DOMAIN, MAX_ITEMS).map { parser.parseProject(it.payloadJson) },
            tasks = store.cachedEntities(TASKS_DOMAIN, MAX_ITEMS).map { parser.parseTask(it.payloadJson) },
            freshness = SharedReadFreshness.CURRENT,
            message = message,
        )
        return currentSnapshot
    }

    private fun cachedSnapshot(
        freshness: SharedReadFreshness,
        message: String,
    ): SharedReadSnapshot {
        val store = syncStore ?: return SharedReadSnapshot(freshness = freshness, message = message)
        return try {
            SharedReadSnapshot(
                projects = store.cachedEntities(PROJECTS_DOMAIN, MAX_ITEMS).map { parser.parseProject(it.payloadJson) },
                tasks = store.cachedEntities(TASKS_DOMAIN, MAX_ITEMS).map { parser.parseTask(it.payloadJson) },
                freshness = freshness,
                message = message,
            )
        } catch (_: Exception) {
            SharedReadSnapshot(freshness = SharedReadFreshness.ERROR, message = "Local shared-data cache is unavailable")
        }
    }

    private fun readProjects(activeSession: DeviceSession): List<SharedProject> =
        readPages(PROJECTS_PATH, activeSession, parser::parseProjects) { it.id }

    private fun readTasks(activeSession: DeviceSession): List<SharedTask> =
        readPages(TASKS_PATH, activeSession, parser::parseTasks) { it.id }

    private fun <T> readPages(
        basePath: String,
        activeSession: DeviceSession,
        parseItems: (String) -> List<T>,
        identity: (T) -> String,
    ): List<T> {
        val result = ArrayList<T>()
        val seenItems = HashSet<String>()
        val seenCursors = HashSet<String>()
        var cursor: String? = null
        repeat(MAX_PAGES) {
            val requestPath = buildString {
                append(basePath)
                append("?limit=")
                append(PAGE_SIZE)
                cursor?.let {
                    append("&cursor=")
                    append(it)
                }
            }
            val json = transport.getJson(requestPath, activeSession)
            val page = parseItems(json)
            if (page.size > PAGE_SIZE || result.size + page.size > MAX_ITEMS) {
                throw IOException("Core Lite shared read exceeded the bounded item limit")
            }
            page.forEach { item ->
                if (!seenItems.add(identity(item))) {
                    throw IOException("Core Lite repeated an item across pages")
                }
                result.add(item)
            }
            val next = parser.parseNextCursor(json) ?: return result
            if (!seenCursors.add(next)) {
                throw IOException("Core Lite repeated a page cursor")
            }
            cursor = next
        }
        throw IOException("Core Lite shared read exceeded the bounded page limit")
    }

    private fun validSession(): DeviceSession {
        val cached = session
        if (cached != null && cached.expiresAt.isAfter(now().plusSeconds(30))) {
            return cached
        }
        return transport.issueSession().also { session = it }
    }

    private fun handleExpiredSession(): SharedReadSnapshot {
        session = null
        ownerGrantDenied = false
        return try {
            val renewed = transport.issueSession()
            session = renewed
            if (READ_SCOPE !in renewed.scopes) {
                ownerGrantDenied = true
                accessDeniedSnapshot()
            } else {
                refreshFromCore(renewed, "Session renewed; data refreshed from Core Lite")
            }
        } catch (error: DeviceIdentityException) {
            SharedReadSnapshot(
                freshness = SharedReadFreshness.SESSION_EXPIRED,
                message = "Device identity needs owner-authorized re-enrollment",
            ).also { currentSnapshot = it }
        } catch (error: BridgeHttpException) {
            when (error.statusCode) {
                403 -> {
                    ownerGrantDenied = true
                    accessDeniedSnapshot()
                }
                401 -> SharedReadSnapshot(
                    freshness = SharedReadFreshness.SESSION_EXPIRED,
                    message = "Device is no longer trusted; owner re-approval is required",
                ).also { currentSnapshot = it }
                else -> staleOrOffline("Unable to renew the Bridge session")
            }
        } catch (error: Exception) {
            staleOrOffline("Unable to renew the Bridge session")
        }
    }

    private fun handlePairingChanged(): SharedReadSnapshot {
        session = null
        val store = syncStore
        if (store != null) {
            val binding = try {
                transport.pairingIdentity()
            } catch (_: Exception) {
                null
            }
            if (binding == null) store.clearSharedCacheBinding()
            else store.ensureSharedCacheBinding(binding)
        }
        currentSnapshot = SharedReadSnapshot(
            freshness = SharedReadFreshness.OFFLINE,
            message = "Bridge pairing changed; previous shared cache was cleared",
        )
        return currentSnapshot
    }

    private fun accessDeniedSnapshot(): SharedReadSnapshot {
        // A revoked READ_SCOPE must not leave durable rows available after process restart.
        syncStore?.clearSharedCacheBinding()
        currentSnapshot = SharedReadSnapshot(
            freshness = SharedReadFreshness.ACCESS_DENIED,
            message = "Owner approval is required for project and task access",
        )
        return currentSnapshot
    }

    private fun staleOrOffline(message: String): SharedReadSnapshot {
        currentSnapshot = if (
            currentSnapshot.projects.isNotEmpty() || currentSnapshot.tasks.isNotEmpty()
        ) {
            currentSnapshot.copy(freshness = SharedReadFreshness.STALE, message = message)
        } else {
            SharedReadSnapshot(freshness = SharedReadFreshness.OFFLINE, message = message)
        }
        return currentSnapshot
    }

    companion object {
        private const val READ_SCOPE = "device:projects:read"
        private const val PROJECTS_DOMAIN = "projects"
        private const val TASKS_DOMAIN = "tasks"
        private const val PROJECTS_PATH = "/bridge/v1/projects"
        private const val TASKS_PATH = "/bridge/v1/tasks"
        private const val PAGE_SIZE = 10
        private const val MAX_PAGES = 20
        private const val MAX_ITEMS = 200
        private val IDENTIFIER_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
    }
}
