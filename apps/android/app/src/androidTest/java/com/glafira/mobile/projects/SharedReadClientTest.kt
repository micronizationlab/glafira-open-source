package com.glafira.mobile.projects

import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.DeviceSession
import com.glafira.mobile.sync.OutboxStore
import androidx.test.core.app.ApplicationProvider
import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.json.JSONObject
import org.junit.Test
import java.time.Instant
import java.util.ArrayDeque
import java.util.UUID

private class FakeSharedReadTransport(
    sessions: List<DeviceSession>,
) : BridgeReadTransport {
    private val sessionQueue = ArrayDeque(sessions)
    private val errors = mutableMapOf<String, ArrayDeque<BridgeHttpException>>()
    private val responses = mutableMapOf<String, ArrayDeque<String>>()
    private val postResponses = mutableMapOf<String, ArrayDeque<String>>()
    private val postErrors = mutableMapOf<String, ArrayDeque<BridgeHttpException>>()
    var pairingIdentityValue: String? = null
    var sessionError: BridgeHttpException? = null
    var issuedSessions = 0
        private set

    override fun issueSession(): DeviceSession {
        issuedSessions += 1
        sessionError?.let { throw it }
        if (sessionQueue.isEmpty()) throw BridgeHttpException(401, "No test session")
        return sessionQueue.removeFirst()
    }

    override fun getJson(path: String, session: DeviceSession): String {
        val pendingError = errors[path]
        if (pendingError != null && pendingError.isNotEmpty()) throw pendingError.removeFirst()
        val queue = responses[path] ?: throw AssertionError("Unexpected read path: $path")
        if (queue.isEmpty()) throw AssertionError("No test response for $path")
        return queue.removeFirst()
    }

    override fun pairingIdentity(): String? = pairingIdentityValue

    override fun postJson(path: String, session: DeviceSession): String {
        val pendingError = postErrors[path]
        if (pendingError != null && pendingError.isNotEmpty()) throw pendingError.removeFirst()
        val queue = postResponses[path] ?: throw AssertionError("Unexpected POST path: $path")
        if (queue.isEmpty()) throw AssertionError("No test POST response for $path")
        return queue.removeFirst()
    }

    fun enqueueResponse(path: String, response: String) {
        responses.getOrPut(path) { ArrayDeque() }.addLast(response)
    }

    fun enqueuePostResponse(path: String, response: String) {
        postResponses.getOrPut(path) { ArrayDeque() }.addLast(response)
    }

    fun enqueuePostError(path: String, error: BridgeHttpException) {
        postErrors.getOrPut(path) { ArrayDeque() }.addLast(error)
    }

    fun enqueueError(path: String, error: BridgeHttpException) {
        errors.getOrPut(path) { ArrayDeque() }.addLast(error)
    }
}

private val fakeParser = object : SharedReadParser {
    override fun parseProjects(json: String) = when (json) {
        "projects-page-1" -> listOf(SharedProject("project-1", 3, "Alpha", "First page"))
        "projects-page-2" -> listOf(SharedProject("project-2", 4, "Beta", "Second page"))
        else -> listOf(SharedProject("project-1", 3, if (json == "fresh-projects") "Fresh" else "Alpha", "Owner-visible project"))
    }

    override fun parseTasks(json: String) = listOf(
        SharedTask("task-1", 4, "Ship", null, "todo", null, null, emptyList())
    )

    override fun parseProject(json: String) = SharedProject("project-1", 3, "Alpha", "Owner-visible project")

    override fun parseTask(json: String) = SharedTask("task-1", 4, "Ship", null, "todo", null, null, emptyList())

    override fun parseNextCursor(json: String): String? =
        if (json == "projects-page-1") "cursor_page_2" else null
}

class SharedReadClientTest {
    private val currentSession = DeviceSession(
        "test-access-token-current-session-000000000000",
        Instant.parse("2026-12-11T12:00:00Z"),
        setOf("device:session:self", "device:projects:read"),
    )

    private fun client(
        transport: FakeSharedReadTransport,
        paired: Boolean = true,
    ) = SharedReadClient(
        isPaired = { paired },
        transport = transport,
        parser = fakeParser,
        now = { Instant.parse("2026-12-11T11:00:00Z") },
    )

    private fun enqueueOnePage(transport: FakeSharedReadTransport, projectResponse: String = "projects") {
        transport.enqueueResponse("/bridge/v1/projects?limit=10", projectResponse)
        transport.enqueueResponse("/bridge/v1/tasks?limit=10", "tasks")
    }

    private val testContext: Context = ApplicationProvider.getApplicationContext()

    private fun snapshotJson(
        snapshotId: String,
        watermark: Long,
        nextCursor: String?,
        complete: Boolean,
        items: String,
    ): String {
        val cursorJson = JSONObject().apply {
            put("projects", "projects_cursor_$watermark")
            put("tasks", "tasks_cursor_$watermark")
        }
        return JSONObject().apply {
            put("snapshot_id", snapshotId)
            put("expires_at", "2026-12-11T11:30:00Z")
            put("watermark_sequence", watermark)
            put("retained_floor_sequence", 1)
            put("feed_generation", "b".repeat(32))
            put("cursors", cursorJson)
            put("items", org.json.JSONArray(items))
            put("next_cursor", nextCursor ?: JSONObject.NULL)
            put("complete", complete)
        }.toString()
    }

    @Test
    fun durableFullSnapshotIsAppliedAndRestoredFromLocalCache() {
        val name = "shared-read-test-" + UUID.randomUUID() + ".db"
        var store = OutboxStore(testContext, databaseName = name)
        val transport = FakeSharedReadTransport(listOf(currentSession))
        transport.enqueuePostResponse(
            "/bridge/v1/snapshots?limit=250",
            snapshotJson(
                "a".repeat(32), 5L, null, true,
                """[
                    {"kind":"entity","domain":"projects","data":{"id":"project-1","version":3,"created_at":"2026-12-11T10:00:00Z","updated_at":"2026-12-11T10:01:00Z","name":"Alpha"}},
                    {"kind":"entity","domain":"tasks","data":{"id":"task-1","version":4,"created_at":"2026-12-11T10:00:00Z","updated_at":"2026-12-11T10:01:00Z","title":"Ship","status":"todo"}}
                ]""",
            ),
        )
        val readClient = SharedReadClient(
            isPaired = { true },
            transport = transport,
            parser = AndroidJsonSharedReadParser(),
            now = { Instant.parse("2026-12-11T11:00:00Z") },
            syncStore = store,
        )

        val result = readClient.refresh()
        assertEquals(SharedReadFreshness.CURRENT, result.freshness)
        assertEquals("Alpha", result.projects.single().name)
        assertEquals("Ship", result.tasks.single().title)
        assertEquals("projects_cursor_5", store.domainSyncState("projects")?.cursor)
        assertEquals("tasks_cursor_5", store.domainSyncState("tasks")?.cursor)
        store.close()

        store = OutboxStore(testContext, databaseName = name)
        val restored = SharedReadClient(
            isPaired = { true },
            transport = FakeSharedReadTransport(emptyList()).apply {
                sessionError = BridgeHttpException(503, "Core Lite unavailable")
            },
            parser = AndroidJsonSharedReadParser(),
            syncStore = store,
        ).refresh()
        assertEquals(SharedReadFreshness.STALE, restored.freshness)
        assertEquals("Alpha", restored.projects.single().name)
        assertEquals("Ship", restored.tasks.single().title)
        store.close()
        testContext.deleteDatabase(name)
    }

    @Test
    fun changedBridgePairingClearsOldSharedDataBeforeNewNetworkAttempt() {
        val name = "shared-read-pairing-" + UUID.randomUUID() + ".db"
        val store = OutboxStore(testContext, databaseName = name)
        val originalTransport = FakeSharedReadTransport(listOf(currentSession)).apply {
            pairingIdentityValue = "bridge-a"
            enqueuePostResponse(
                "/bridge/v1/snapshots?limit=250",
                snapshotJson(
                    "a".repeat(32), 5L, null, true,
                    """[{"kind":"entity","domain":"projects","data":{"id":"old-owner-project","version":1,"created_at":"2026-12-11T10:00:00Z","updated_at":"2026-12-11T10:00:00Z","name":"Old owner"}}]""",
                ),
            )
        }
        SharedReadClient(
            { true }, originalTransport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        ).refresh()
        assertEquals("old-owner-project", store.cachedEntities("projects", 10).single().aggregateId)

        val replacementTransport = FakeSharedReadTransport(listOf(currentSession)).apply {
            pairingIdentityValue = "bridge-b"
            enqueuePostError(
                "/bridge/v1/snapshots?limit=250",
                BridgeHttpException(503, "new Bridge is temporarily unavailable"),
            )
        }
        val replacement = SharedReadClient(
            { true }, replacementTransport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        ).refresh()
        assertTrue(replacement.projects.isEmpty())
        assertTrue(store.cachedEntities("projects", 10).isEmpty())
        assertNull(store.domainSyncState("projects"))
        store.close()
        testContext.deleteDatabase(name)
    }

    @Test
    fun interruptedSnapshotKeepsOldCacheAndResumesWithoutCreatingAnotherSnapshot() {
        val name = "shared-read-resume-" + UUID.randomUUID() + ".db"
        val store = OutboxStore(testContext, databaseName = name)
        val initialTransport = FakeSharedReadTransport(listOf(currentSession))
        initialTransport.enqueuePostResponse(
            "/bridge/v1/snapshots?limit=250",
            snapshotJson(
                "a".repeat(32), 5L, null, true,
                """[{"kind":"entity","domain":"projects","data":{"id":"project-old","version":1,"created_at":"2026-12-11T10:00:00Z","updated_at":"2026-12-11T10:00:00Z","name":"Old"}}]""",
            ),
        )
        SharedReadClient(
            { true }, initialTransport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        ).refresh()

        val snapshotId = "c".repeat(32)
        val interruptedTransport = FakeSharedReadTransport(listOf(currentSession))
        interruptedTransport.enqueueError(
            "/bridge/v1/changes/projects?limit=32&cursor=projects_cursor_5",
            BridgeHttpException(410, "resync required"),
        )
        interruptedTransport.enqueuePostResponse(
            "/bridge/v1/snapshots?limit=250",
            snapshotJson(
                snapshotId, 8L, "snapshot_page_1", false,
                """[{"kind":"entity","domain":"projects","data":{"id":"project-new","version":1,"created_at":"2026-12-11T10:02:00Z","updated_at":"2026-12-11T10:02:00Z","name":"New"}}]""",
            ),
        )
        interruptedTransport.enqueueError(
            "/bridge/v1/snapshots/$snapshotId?limit=250&cursor=snapshot_page_1",
            BridgeHttpException(503, "temporarily unavailable"),
        )
        val interrupted = SharedReadClient(
            { true }, interruptedTransport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        ).refresh()
        assertEquals(SharedReadFreshness.STALE, interrupted.freshness)
        assertEquals(listOf("project-old"), interrupted.projects.map { it.id })
        assertEquals("snapshot_page_1", store.pagedSnapshotState()?.nextCursor)

        val resumedTransport = FakeSharedReadTransport(listOf(currentSession))
        resumedTransport.enqueueError(
            "/bridge/v1/changes/projects?limit=32&cursor=projects_cursor_5",
            BridgeHttpException(410, "resync required"),
        )
        resumedTransport.enqueueResponse(
            "/bridge/v1/snapshots/$snapshotId?limit=250&cursor=snapshot_page_1",
            snapshotJson(
                snapshotId, 8L, null, true,
                """[{"kind":"tombstone","domain":"projects","data":{"domain":"projects","id":"project-old","version":2,"deleted_at":"2026-12-11T10:03:00Z"}}]""",
            ),
        )
        val resumed = SharedReadClient(
            { true }, resumedTransport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        ).refresh()
        assertEquals(SharedReadFreshness.CURRENT, resumed.freshness)
        assertEquals(listOf("project-new"), resumed.projects.map { it.id })
        assertNull(store.pagedSnapshotState())
        store.close()
        testContext.deleteDatabase(name)
    }

    @Test
    fun expiredChangeCursorUsesPagedSnapshotAndPromotesOnlyAfterFinalPage() {
        val name = "shared-read-resync-" + UUID.randomUUID() + ".db"
        val store = OutboxStore(testContext, databaseName = name)
        val initialTransport = FakeSharedReadTransport(listOf(currentSession))
        initialTransport.enqueuePostResponse(
            "/bridge/v1/snapshots?limit=250",
            snapshotJson(
                "a".repeat(32), 5L, null, true,
                """[{"kind":"entity","domain":"projects","data":{"id":"project-old","version":1,"created_at":"2026-12-11T10:00:00Z","updated_at":"2026-12-11T10:00:00Z","name":"Old"}}]""",
            ),
        )
        val initialClient = SharedReadClient(
            { true }, initialTransport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        )
        assertEquals(SharedReadFreshness.CURRENT, initialClient.refresh().freshness)
        assertEquals("project-old", store.cachedEntities("projects", 200).single().aggregateId)

        val transport = FakeSharedReadTransport(listOf(currentSession))
        transport.enqueueError(
            "/bridge/v1/changes/projects?limit=32&cursor=projects_cursor_5",
            BridgeHttpException(410, "resync required"),
        )
        val snapshotId = "c".repeat(32)
        transport.enqueuePostResponse(
            "/bridge/v1/snapshots?limit=250",
            snapshotJson(
                snapshotId, 8L, "snapshot_page_1", false,
                """[{"kind":"entity","domain":"projects","data":{"id":"project-new","version":1,"created_at":"2026-12-11T10:02:00Z","updated_at":"2026-12-11T10:02:00Z","name":"New"}}]""",
            ),
        )
        transport.enqueueResponse(
            "/bridge/v1/snapshots/$snapshotId?limit=250&cursor=snapshot_page_1",
            snapshotJson(
                snapshotId, 8L, null, true,
                """[{"kind":"tombstone","domain":"projects","data":{"domain":"projects","id":"project-old","version":2,"deleted_at":"2026-12-11T10:03:00Z"}}]""",
            ),
        )
        val readClient = SharedReadClient(
            { true }, transport, AndroidJsonSharedReadParser(),
            { Instant.parse("2026-12-11T11:00:00Z") }, store,
        )
        val result = readClient.refresh()
        assertEquals(SharedReadFreshness.CURRENT, result.freshness)
        assertEquals(listOf("project-new"), result.projects.map { it.id })
        assertEquals(listOf("project-old"), store.cachedTombstones().map { it.aggregateId })
        assertNull(store.pagedSnapshotState())
        store.close()
        testContext.deleteDatabase(name)
    }

    @Test
    fun authorizedReadReturnsAllowlistedCoreModels() {
        val transport = FakeSharedReadTransport(listOf(currentSession))
        enqueueOnePage(transport)

        val result = client(transport).refresh()

        assertEquals(SharedReadFreshness.CURRENT, result.freshness)
        assertEquals("Alpha", result.projects.single().name)
        assertEquals("Ship", result.tasks.single().title)
        assertEquals(3L, result.projects.single().version)
    }

    @Test
    fun missingOwnerGrantDoesNotCreateRepeatedSessionsUntilExplicitRefresh() {
        val noReadScope = currentSession.copy(scopes = setOf("device:session:self"))
        val transport = FakeSharedReadTransport(listOf(noReadScope, currentSession))
        val readClient = client(transport)

        assertEquals(SharedReadFreshness.ACCESS_DENIED, readClient.refresh().freshness)
        assertEquals(1, transport.issuedSessions)
        assertEquals(SharedReadFreshness.ACCESS_DENIED, readClient.refresh().freshness)
        assertEquals(1, transport.issuedSessions)

        enqueueOnePage(transport)
        assertEquals(SharedReadFreshness.CURRENT, readClient.refresh(forceSessionRenewal = true).freshness)
        assertEquals(2, transport.issuedSessions)
    }

    @Test
    fun connectionLossMarksExistingDataStale() {
        val transport = FakeSharedReadTransport(listOf(currentSession))
        enqueueOnePage(transport)
        val readClient = client(transport)
        assertEquals(SharedReadFreshness.CURRENT, readClient.refresh().freshness)

        transport.enqueueError("/bridge/v1/projects?limit=10", BridgeHttpException(0, "offline"))
        val stale = readClient.refresh()

        assertEquals(SharedReadFreshness.STALE, stale.freshness)
        assertEquals("Alpha", stale.projects.single().name)
    }

    @Test
    fun accessRevocationClearsCachedSharedDataWithoutIssuingAnotherSession() {
        val transport = FakeSharedReadTransport(listOf(currentSession))
        enqueueOnePage(transport)
        val readClient = client(transport)
        readClient.refresh()
        transport.enqueueError("/bridge/v1/projects?limit=10", BridgeHttpException(403, "revoked"))

        val denied = readClient.refresh()

        assertEquals(SharedReadFreshness.ACCESS_DENIED, denied.freshness)
        assertTrue(denied.projects.isEmpty())
        assertTrue(denied.tasks.isEmpty())
        assertEquals(1, transport.issuedSessions)
        assertEquals(SharedReadFreshness.ACCESS_DENIED, readClient.refresh().freshness)
        assertEquals(1, transport.issuedSessions)
    }

    @Test
    fun expiredSessionIsReissuedOnceAndDataRefreshes() {
        val transport = FakeSharedReadTransport(listOf(currentSession, currentSession))
        transport.enqueueError("/bridge/v1/projects?limit=10", BridgeHttpException(401, "expired"))
        enqueueOnePage(transport, "fresh-projects")

        val result = client(transport).refresh()

        assertEquals(SharedReadFreshness.CURRENT, result.freshness)
        assertEquals("Fresh", result.projects.single().name)
        assertEquals(2, transport.issuedSessions)
    }

    @Test
    fun listReadsFollowServerCursorWithinBoundedPages() {
        val transport = FakeSharedReadTransport(listOf(currentSession))
        transport.enqueueResponse("/bridge/v1/projects?limit=10", "projects-page-1")
        transport.enqueueResponse(
            "/bridge/v1/projects?limit=10&cursor=cursor_page_2",
            "projects-page-2",
        )
        transport.enqueueResponse("/bridge/v1/tasks?limit=10", "tasks")

        val result = client(transport).refresh()

        assertEquals(SharedReadFreshness.CURRENT, result.freshness)
        assertEquals(listOf("project-1", "project-2"), result.projects.map { it.id })
    }

    @Test
    fun detailNotFoundMarksPreviouslyCurrentListStale() {
        val transport = FakeSharedReadTransport(listOf(currentSession))
        enqueueOnePage(transport)
        val readClient = client(transport)
        readClient.refresh()
        transport.enqueueError(
            "/bridge/v1/projects/project-1",
            BridgeHttpException(404, "not found"),
        )

        try {
            readClient.projectDetail("project-1")
            throw AssertionError("Expected missing project")
        } catch (_: BridgeHttpException) {
        }

        assertEquals(SharedReadFreshness.STALE, readClient.snapshot().freshness)
        assertEquals("Alpha", readClient.snapshot().projects.single().name)
    }

    @Test
    fun detailAuthorizationRevocationClearsCurrentSharedData() {
        val transport = FakeSharedReadTransport(listOf(currentSession))
        enqueueOnePage(transport)
        val readClient = client(transport)
        readClient.refresh()
        transport.enqueueError(
            "/bridge/v1/tasks/task-1",
            BridgeHttpException(403, "revoked"),
        )

        try {
            readClient.taskDetail("task-1")
            throw AssertionError("Expected denied task detail")
        } catch (_: BridgeHttpException) {
        }

        assertEquals(SharedReadFreshness.ACCESS_DENIED, readClient.snapshot().freshness)
        assertTrue(readClient.snapshot().projects.isEmpty())
        assertTrue(readClient.snapshot().tasks.isEmpty())
    }

    @Test
    fun jsonParserValidatesContinuationCursorShape() {
        val parser = AndroidJsonSharedReadParser()
        assertEquals(
            "cursor_123",
            parser.parseNextCursor("""{"items":[],"next_cursor":"cursor_123"}"""),
        )
        assertEquals(null, parser.parseNextCursor("""{"items":[],"next_cursor":null}"""))
        try {
            parser.parseNextCursor("""{"items":[],"next_cursor":"cursor+with/slash"}""")
            throw AssertionError("Expected unsafe cursor rejection")
        } catch (_: java.io.IOException) {
        }
        try {
            parser.parseNextCursor("""{"items":[]}""")
            throw AssertionError("Expected missing cursor rejection")
        } catch (_: java.io.IOException) {
        }
    }

    @Test
    fun revokedReadGrantClearsDurableCacheBeforeOfflineRestart() {
        val name = "shared-read-revoked-" + UUID.randomUUID() + ".db"
        var store = OutboxStore(testContext, databaseName = name)
        val pairing = "bridge-a"
        val authorizedTransport = FakeSharedReadTransport(listOf(currentSession)).apply {
            pairingIdentityValue = pairing
            enqueuePostResponse(
                "/bridge/v1/snapshots?limit=250",
                snapshotJson(
                    "a".repeat(32), 5L, null, true,
                    """[{"kind":"entity","domain":"projects","data":{"id":"revoked-project","version":1,"created_at":"2026-12-11T10:00:00Z","updated_at":"2026-12-11T10:00:00Z","name":"Private"}}]""",
                ),
            )
        }
        val authorized = SharedReadClient(
            isPaired = { true },
            transport = authorizedTransport,
            parser = AndroidJsonSharedReadParser(),
            syncStore = store,
        ).refresh()
        assertEquals(SharedReadFreshness.CURRENT, authorized.freshness)
        assertEquals("revoked-project", store.cachedEntities("projects", 10).single().aggregateId)
        store.close()

        store = OutboxStore(testContext, databaseName = name)
        val deniedSession = DeviceSession(
            "test-access-token-denied-session-000000000000",
            Instant.parse("2026-12-11T12:00:00Z"),
            setOf("device:session:self"),
        )
        val denied = SharedReadClient(
            isPaired = { true },
            transport = FakeSharedReadTransport(listOf(deniedSession)).apply {
                pairingIdentityValue = pairing
            },
            parser = AndroidJsonSharedReadParser(),
            syncStore = store,
        ).refresh()
        assertEquals(SharedReadFreshness.ACCESS_DENIED, denied.freshness)
        assertTrue(store.cachedEntities().isEmpty())
        assertTrue(store.cachedTombstones().isEmpty())
        store.close()

        store = OutboxStore(testContext, databaseName = name)
        val offline = SharedReadClient(
            isPaired = { true },
            transport = FakeSharedReadTransport(emptyList()).apply {
                pairingIdentityValue = pairing
                sessionError = BridgeHttpException(503, "Core Lite unavailable")
            },
            parser = AndroidJsonSharedReadParser(),
            syncStore = store,
        ).refresh()
        assertEquals(SharedReadFreshness.OFFLINE, offline.freshness)
        assertTrue(offline.projects.isEmpty())
        assertTrue(offline.tasks.isEmpty())
        store.close()
        testContext.deleteDatabase(name)
    }

    @Test
    fun unpairedDeviceDoesNotAttemptNetworkSession() {
        val transport = FakeSharedReadTransport(emptyList())
        val result = client(transport, paired = false).refresh()
        assertEquals(SharedReadFreshness.NOT_PAIRED, result.freshness)
        assertEquals(0, transport.issuedSessions)
    }
}
