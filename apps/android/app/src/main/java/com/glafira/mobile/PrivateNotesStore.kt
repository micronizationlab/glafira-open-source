package com.glafira.mobile

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper

data class PrivateNote(val id: Long, val title: String, val body: String, val createdAt: Long, val updatedAt: Long)

/** Device-local notes store. It has no Bridge, outbox, backup, or network integration. */
class PrivateNotesStore(context: Context) : SQLiteOpenHelper(context.applicationContext, DATABASE_NAME, null, DATABASE_VERSION) {
    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL("""
            CREATE TABLE $TABLE_NOTES (
                $COLUMN_ID INTEGER PRIMARY KEY AUTOINCREMENT,
                $COLUMN_TITLE TEXT NOT NULL,
                $COLUMN_BODY TEXT NOT NULL,
                $COLUMN_CREATED_AT INTEGER NOT NULL,
                $COLUMN_UPDATED_AT INTEGER NOT NULL
            )
        """.trimIndent())
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        throw IllegalStateException("Unsupported private-notes database upgrade: $oldVersion -> $newVersion")
    }

    fun listNotes(): List<PrivateNote> {
        val notes = mutableListOf<PrivateNote>()
        readableDatabase.query(TABLE_NOTES, arrayOf(COLUMN_ID, COLUMN_TITLE, COLUMN_BODY, COLUMN_CREATED_AT, COLUMN_UPDATED_AT),
            null, null, null, null, "$COLUMN_UPDATED_AT DESC, $COLUMN_ID DESC").use { cursor ->
            while (cursor.moveToNext()) notes += PrivateNote(cursor.getLong(0), cursor.getString(1), cursor.getString(2), cursor.getLong(3), cursor.getLong(4))
        }
        return notes
    }

    fun createNote(title: String, body: String): Long {
        val normalizedTitle = validateTitle(title)
        val normalizedBody = validateBody(body)
        val now = System.currentTimeMillis()
        val values = ContentValues().apply {
            put(COLUMN_TITLE, normalizedTitle); put(COLUMN_BODY, normalizedBody)
            put(COLUMN_CREATED_AT, now); put(COLUMN_UPDATED_AT, now)
        }
        return writableDatabase.insertOrThrow(TABLE_NOTES, null, values)
    }

    fun updateNote(id: Long, title: String, body: String) {
        require(id > 0) { "Invalid note identifier" }
        val values = ContentValues().apply {
            put(COLUMN_TITLE, validateTitle(title)); put(COLUMN_BODY, validateBody(body))
            put(COLUMN_UPDATED_AT, System.currentTimeMillis())
        }
        check(writableDatabase.update(TABLE_NOTES, values, "$COLUMN_ID = ?", arrayOf(id.toString())) == 1) {
            "Private note no longer exists"
        }
    }

    fun deleteNote(id: Long) {
        require(id > 0) { "Invalid note identifier" }
        writableDatabase.delete(TABLE_NOTES, "$COLUMN_ID = ?", arrayOf(id.toString()))
    }

    private fun validateTitle(title: String): String {
        val normalized = title.trim()
        require(normalized.isNotEmpty()) { "A note title is required" }
        require(normalized.length <= MAX_TITLE_LENGTH) { "Note title is too long" }
        return normalized
    }

    private fun validateBody(body: String): String {
        require(body.length <= MAX_BODY_LENGTH) { "Note body is too long" }
        return body
    }

    companion object {
        const val DATABASE_NAME = "glafira_private_notes.db"
        private const val DATABASE_VERSION = 1
        private const val TABLE_NOTES = "private_notes"
        private const val COLUMN_ID = "id"
        private const val COLUMN_TITLE = "title"
        private const val COLUMN_BODY = "body"
        private const val COLUMN_CREATED_AT = "created_at"
        private const val COLUMN_UPDATED_AT = "updated_at"
        const val MAX_TITLE_LENGTH = 200
        const val MAX_BODY_LENGTH = 10000
    }
}
