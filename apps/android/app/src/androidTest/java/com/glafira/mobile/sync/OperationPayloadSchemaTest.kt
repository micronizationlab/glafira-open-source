package com.glafira.mobile.sync

import org.json.JSONObject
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
            JSONObject().put(
                "text",
                "Обычная заметка: план на завтра. Public reference 123e4567-e89b-12d3-a456-426614174000"
            ).put("labels", org.json.JSONArray().put("😀".repeat(65)))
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
