package com.glafira.mobile.sync

import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale

/**
 * Versioned allowlist for the Stage 1 operation payloads currently defined by
 * the Core Lite journal tests. Unknown domains, operations, versions and fields
 * fail closed. Free text is limited to note text and labels.
 */
object OperationPayloadSchema {
    const val CURRENT_VERSION: Int = 1

    private val secretKeyParts = listOf(
        "password", "passwd", "secret", "token", "apikey", "privatekey",
        "credential", "authorization", "bearer", "recovery", "mnemonic",
        "seedphrase", "signingkey", "encryptionkey"
    )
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
    private val uuid = Regex("^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")

    fun validate(
        domain: String,
        operationType: String,
        schemaVersion: Int,
        payload: JSONObject
    ) {
        require(schemaVersion == CURRENT_VERSION) { "unsupported operation payload schema version" }
        require(domain == "notes") { "unsupported operation domain" }

        val keys = payload.keys().asSequence().toSet()
        require(keys.none(::containsSecretKey)) { "secret-bearing fields are not allowed in operation payloads" }
        val allowed = when (operationType) {
            "note.create" -> setOf("text", "labels")
            "note.update" -> setOf("text", "labels")
            "note.delete" -> emptySet()
            else -> throw IllegalArgumentException("unsupported operation type")
        }
        require(keys.all { it in allowed }) { "operation payload contains unsupported fields" }
        when (operationType) {
            "note.create" -> require("text" in keys) { "note.create requires text" }
            "note.update" -> require(keys.isNotEmpty()) { "note.update requires a mutable field" }
            "note.delete" -> require(keys.isEmpty()) { "note.delete payload must be empty" }
        }

        if ("text" in keys) {
            val text = payload.opt("text")
            require(text is String) { "note text must be a string" }
            require(!looksLikeCredential(text)) { "note text contains recognizable credential material" }
        }
        if ("labels" in keys) {
            val labels = payload.opt("labels")
            require(labels is JSONArray && labels.length() <= 64) {
                "note labels must be an array of at most 64 strings"
            }
            for (index in 0 until labels.length()) {
                val label = labels.opt(index)
                require(label is String && label.codePointCount(0, label.length) <= 128) {
                    "each note label must be a string of at most 128 characters"
                }
                require(!looksLikeCredential(label)) {
                    "note label contains recognizable credential material"
                }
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
            opaque.findAll(candidate).any { !uuid.matches(it.value) && it.value.toSet().size >= 10 }
    }

    private fun containsSecretKey(key: String): Boolean {
        val normalized = key.lowercase(Locale.ROOT).filter { it in 'a'..'z' || it in '0'..'9' }
        return secretKeyParts.any(normalized::contains)
    }
}
