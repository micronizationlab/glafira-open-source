package com.glafira.mobile.sync

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class OperationPayloadSchemaTest {
    @Test
    fun acceptsOnlyDeclaredNotePayloadShapes() {
        OperationPayloadSchema.validate(
            "notes", "note.create", 1,
            JSONObject("""{"text":"hello","labels":["work","personal"]}""")
        )
        OperationPayloadSchema.validate(
            "notes", "note.update", 1,
            JSONObject("""{"text":"updated"}""")
        )
        OperationPayloadSchema.validate(
            "notes", "note.update", 1,
            JSONObject("""{"labels":[]}""")
        )
        OperationPayloadSchema.validate("notes", "note.delete", 1, JSONObject())
    }


    @Test
    fun acceptsSharedProjectAndTaskPayloadShapes() {
        OperationPayloadSchema.validate(
            "projects", "project.create", 1,
            JSONObject("""{"name":"Roadmap","description":"Shared project"}""")
        )
        OperationPayloadSchema.validate(
            "projects", "project.update", 1,
            JSONObject("""{"description":""}""")
        )
        OperationPayloadSchema.validate("projects", "project.delete", 1, JSONObject())
        OperationPayloadSchema.validate(
            "tasks", "task.create", 1,
            JSONObject(
                """{"title":"Ship Core","description":"Milestone","project_id":"project-1","status":"in_progress","due_at":"2026-12-31T12:00:00Z","labels":["release"]}"""
            )
        )
        OperationPayloadSchema.validate(
            "tasks", "task.update", 1,
            JSONObject("""{"status":"done"}""")
        )
        OperationPayloadSchema.validate("tasks", "task.delete", 1, JSONObject())
    }

    @Test
    fun rejectsInvalidSharedFieldsAndCredentialLikeText() {
        val invalid = listOf(
            "projects" to ("project.create" to """{"name":"x","private":true}"""),
            "projects" to ("project.create" to """{"name":""}"""),
            "projects" to ("project.update" to """{}"""),
            "tasks" to ("task.create" to """{"title":7}"""),
            "tasks" to ("task.create" to """{"title":"x","status":"blocked"}"""),
            "tasks" to ("task.create" to """{"title":"x","project_id":"../escape"}"""),
            "tasks" to ("task.create" to """{"title":"x","due_at":"2026-12-31T12:00:00"}"""),
            "tasks" to ("task.update" to """{}"""),
            "tasks" to ("task.update" to """{"title":"Bearer abcdefghijklmnop"}""")
        )
        invalid.forEach { (domain, operation) ->
            assertThrows(IllegalArgumentException::class.java) {
                OperationPayloadSchema.validate(
                    domain, operation.first, 1, JSONObject(operation.second)
                )
            }
        }
    }

    @Test
    fun outboxEnvelopeAcceptsSharedTaskAndProjectOperations() {
        val createdAt = 1_700_000_000_000L
        val expiresAt = createdAt + OutboxOperation.IDEMPOTENCY_HORIZON_MILLIS
        val task = OutboxOperation.create(
            operationId = "task-create-1",
            idempotencyKey = "task-idempotency-1",
            ownerId = "owner-001",
            deviceId = "device-001",
            sessionId = "session-001",
            domain = "tasks",
            aggregateId = "task-001",
            operationType = "task.create",
            schemaVersion = 1,
            payload = """{"title":"Ship Core"}""".toByteArray(),
            baseVersion = 0,
            deviceSequence = 1,
            createdAtEpochMillis = createdAt,
            expiresAtEpochMillis = expiresAt
        )
        val project = OutboxOperation.create(
            operationId = "project-create-1",
            idempotencyKey = "project-idempotency-1",
            ownerId = "owner-001",
            deviceId = "device-001",
            sessionId = "session-001",
            domain = "projects",
            aggregateId = "project-001",
            operationType = "project.create",
            schemaVersion = 1,
            payload = """{"name":"Roadmap"}""".toByteArray(),
            baseVersion = 0,
            deviceSequence = 2,
            createdAtEpochMillis = createdAt,
            expiresAtEpochMillis = expiresAt
        )
        assertEquals("tasks", task.domain)
        assertEquals("projects", project.domain)
    }

    @Test
    fun rejectsUnknownDomainOperationVersionAndFields() {
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("tasks", "note.create", 1, JSONObject("""{"text":"x"}"""))
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "task.create", 1, JSONObject("""{"text":"x"}"""))
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "note.create", 2, JSONObject("""{"text":"x"}"""))
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate(
                "notes", "note.create", 1,
                JSONObject("""{"text":"x","owner_id":"not allowed"}""")
            )
        }
    }

    @Test
    fun rejectsMissingFieldsInvalidTypesAndEmptyUpdate() {
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "note.create", 1, JSONObject())
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "note.create", 1, JSONObject("""{"text":7}"""))
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "note.create", 1, JSONObject("""{"text":"x","labels":"work"}"""))
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "note.update", 1, JSONObject())
        }
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate("notes", "note.delete", 1, JSONObject("""{"text":"not allowed"}"""))
        }
    }

    @Test
    fun rejectsRecognizableAuthMaterialInFreeText() {
        listOf(
            "Bearer abcdefghijklmnop",
            "authorization: Bearer abcdefghijklmnop",
            "-----BEGIN PRIVATE KEY-----",
            "sk-1234567890abcdefghijk",
            "0123456789abcdef0123456789abcdef",
            "client_secret=abc123",
            "token=abc123",
            "AWS_SECRET_ACCESS_KEY=" + "A".repeat(40),
            "AIza" + "A".repeat(35),
            "ghs_" + "A".repeat(40),
            "ya29." + "A".repeat(30),
            "copied JWT: abcdefgh.ijklmnop.qrstuvwx in prose",
            "prefix 0123456789abcdef0123456789abcdef suffix"
        ).forEach { value ->
            assertThrows(IllegalArgumentException::class.java) {
                OperationPayloadSchema.validate(
                    "notes", "note.create", 1,
                    JSONObject().put("text", value)
                )
            }
        }
    }

    @Test
    fun allowsOrdinaryFreeTextAndSupplementaryPlaneLabels() {
        OperationPayloadSchema.validate(
            "notes", "note.create", 1,
            JSONObject().put("text", "Обычная заметка: план на завтра.")
                .put("labels", org.json.JSONArray().put("😀".repeat(65)))
        )
        assertThrows(IllegalArgumentException::class.java) {
            OperationPayloadSchema.validate(
                "notes", "note.create", 1,
                JSONObject().put("text", "hello")
                    .put("labels", org.json.JSONArray().put("😀".repeat(129)))
            )
        }
    }
}
