package com.glafira.mobile.projects

import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeReadTransport
import com.glafira.mobile.bridge.DeviceSession
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.util.ArrayDeque

private class FakeSharedReadTransport(
    sessions: List<DeviceSession>,
) : BridgeReadTransport {
    private val sessionQueue = ArrayDeque(sessions)
    private val errors = mutableMapOf<String, ArrayDeque<BridgeHttpException>>()
    private val responses = mutableMapOf<String, ArrayDeque<String>>()
    var issuedSessions = 0
        private set

    override fun issueSession(): DeviceSession {
        issuedSessions += 1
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

    fun enqueueResponse(path: String, response: String) {
        responses.getOrPut(path) { ArrayDeque() }.addLast(response)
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
    fun unpairedDeviceDoesNotAttemptNetworkSession() {
        val transport = FakeSharedReadTransport(emptyList())
        val result = client(transport, paired = false).refresh()
        assertEquals(SharedReadFreshness.NOT_PAIRED, result.freshness)
        assertEquals(0, transport.issuedSessions)
    }
}
