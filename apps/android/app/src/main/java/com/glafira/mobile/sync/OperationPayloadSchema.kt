package com.glafira.mobile.sync

import org.json.JSONArray
import org.json.JSONObject
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException
import java.util.Locale

/**
 * Versioned allowlist for operation payloads understood by Core Lite.
 * Shared projects and tasks are transportable. Note payload validation is
 * retained for local compatibility; the Core Bridge API does not accept notes.
 */
object OperationPayloadSchema {
    const val CURRENT_VERSION: Int = 1

    private val secretKeyParts = listOf(
        "password", "passwd", "secret", "token", "apikey", "privatekey",
        "credential", "authorization", "bearer", "recovery", "mnemonic",
        "seedphrase", "signingkey", "encryptionkey"
    )
    private val identifier = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
    private val jwt = Regex("\\b[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\.[A-Za-z0-9_-]{8,}\\b")
    private val knownToken = Regex(
        "(sk-|ghp_|gho_|ghs_|github_pat_|xox[baprs]-|AKIA)[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{30,}|ya29\\.[0-9A-Za-z_-]{10,}",
        RegexOption.IGNORE_CASE
    )
    private val authAssignment = Regex(
        "\\b[\\w.-]*(?:password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|token)[\\w.-]*\\s*[:=]",
        RegexOption.IGNORE_CASE
    )
    private val awsSecretAssignment = Regex(
        "\\bAWS[_-]?SECRET[_-]?ACCESS[_-]?KEY\\s*[:=]\\s*[A-Za-z0-9/+=]{32,}",
        RegexOption.IGNORE_CASE
    )
    private val bearer = Regex("\\bBearer\\s+[A-Za-z0-9._~-]{8,}", RegexOption.IGNORE_CASE)
    private val opaque = Regex("(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{32,}(?![A-Za-z0-9_-])")

    fun validate(
        domain: String,
        operationType: String,
        schemaVersion: Int,
        payload: JSONObject
    ) {
        require(schemaVersion == CURRENT_VERSION) { "unsupported operation payload schema version" }

        val (required, allowed) = when (domain to operationType) {
            "notes" to "note.create" -> setOf("text") to setOf("text", "labels")
            "notes" to "note.update" -> emptySet<String>() to setOf("text", "labels")
            "notes" to "note.delete" -> emptySet<String>() to emptySet()
            "projects" to "project.create" -> setOf("name") to setOf("name", "description")
            "projects" to "project.update" -> emptySet<String>() to setOf("name", "description")
            "projects" to "project.delete" -> emptySet<String>() to emptySet()
            "tasks" to "task.create" -> setOf("title") to setOf(
                "title", "description", "project_id", "status", "due_at", "labels"
            )
            "tasks" to "task.update" -> emptySet<String>() to setOf(
                "title", "description", "project_id", "status", "due_at", "labels"
            )
            "tasks" to "task.delete" -> emptySet<String>() to emptySet()
            else -> throw IllegalArgumentException("unsupported operation domain or type")
        }

        val keys = payload.keys().asSequence().toSet()
        require(keys.none(::containsSecretKey)) {
            "secret-bearing fields are not allowed in operation payloads"
        }
        require(keys.all { it in allowed }) { "operation payload contains unsupported fields" }
        require(keys.containsAll(required)) { "operation payload is missing required fields" }
        if (operationType.endsWith(".update")) {
            require(keys.isNotEmpty()) { "$operationType requires a mutable field" }
        }
        if (operationType.endsWith(".delete")) {
            require(keys.isEmpty()) { "$operationType payload must be empty" }
        }

        for (key in keys) {
            when (key) {
                "text" -> validateText(payload, key, 65536)
                "name" -> validateText(payload, key, 160)
                "title" -> validateText(payload, key, 240)
                "description" -> validateText(payload, key, 4096, allowEmpty = true)
                "project_id" -> {
                    val value = requireString(payload, key, 128)
                    require(identifier.matches(value)) { "project_id must be a safe identifier" }
                }
                "status" -> {
                    val value = requireString(payload, key, 32)
                    require(value in setOf("todo", "in_progress", "done", "cancelled")) {
                        "task status is unsupported"
                    }
                }
                "due_at" -> {
                    val value = requireString(payload, key, 40)
                    try {
                        OffsetDateTime.parse(value)
                    } catch (_: DateTimeParseException) {
                        throw IllegalArgumentException("due_at must be an ISO-8601 timestamp with timezone")
                    }
                }
                "labels" -> validateLabels(payload.opt("labels"))
            }
        }
    }

    private fun validateText(
        payload: JSONObject,
        key: String,
        maximumLength: Int,
        allowEmpty: Boolean = false
    ) {
        val value = requireString(payload, key, maximumLength, allowEmpty)
        require(!looksLikeCredential(value)) {
            "$key contains recognizable credential material"
        }
    }

    private fun requireString(
        payload: JSONObject,
        key: String,
        maximumLength: Int,
        allowEmpty: Boolean = false
    ): String {
        val value = payload.opt(key)
        require(value is String) { "$key must be a string" }
        require((allowEmpty || value.isNotBlank()) && value.codePointCount(0, value.length) <= maximumLength) {
            "$key must be non-empty and at most $maximumLength characters"
        }
        return value
    }

    private fun validateLabels(value: Any?) {
        require(value is JSONArray && value.length() <= 64) {
            "labels must be an array of at most 64 strings"
        }
        for (index in 0 until value.length()) {
            val label = value.opt(index)
            require(label is String && label.isNotBlank() && label.codePointCount(0, label.length) <= 128) {
                "each label must be a non-empty string of at most 128 characters"
            }
            require(!looksLikeCredential(label)) {
                "label contains recognizable credential material"
            }
        }
    }

    private fun looksLikeCredential(value: String): Boolean {
        val candidate = value.trim()
        return candidate.startsWith("-----BEGIN", ignoreCase = true) ||
            candidate.contains("PRIVATE KEY-----", ignoreCase = true) ||
            bearer.containsMatchIn(candidate) ||
            authAssignment.containsMatchIn(candidate) ||
            awsSecretAssignment.containsMatchIn(candidate) ||
            jwt.containsMatchIn(candidate) ||
            knownToken.containsMatchIn(candidate) ||
            opaque.findAll(candidate).any { it.value.toSet().size >= 10 }
    }

    private fun containsSecretKey(key: String): Boolean {
        val normalized = key.lowercase(Locale.ROOT).filter { it in 'a'..'z' || it in '0'..'9' }
        return secretKeyParts.any(normalized::contains)
    }
}
