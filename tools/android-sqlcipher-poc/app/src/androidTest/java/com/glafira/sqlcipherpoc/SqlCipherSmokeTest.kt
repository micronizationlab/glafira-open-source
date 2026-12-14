package com.glafira.sqlcipherpoc

import android.database.sqlite.SQLiteException
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import net.zetetic.database.sqlcipher.SQLiteDatabase
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.security.SecureRandom

@RunWith(AndroidJUnit4::class)
class SqlCipherSmokeTest {
    @Test
    fun encryptedDatabaseRoundTripsAndRejectsWrongKey() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val file = File(context.cacheDir, "sqlcipher-compatibility-poc.db")
        SQLiteDatabase.deleteDatabase(file)

        val key = ByteArray(32).also(SecureRandom()::nextBytes)
        System.loadLibrary("sqlcipher")

        val created = SQLiteDatabase.openOrCreateDatabase(file, key, null, null, null)
        try {
            created.execSQL(
                "CREATE TABLE poc_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)"
            )
            created.execSQL(
                "INSERT INTO poc_probe(id, value) VALUES (1, 'encrypted-round-trip')"
            )
        } finally {
            created.close()
        }

        val header = file.inputStream().use { it.readNBytes(16) }
        assertFalse(
            "Encrypted database must not expose the plaintext SQLite header",
            header.contentEquals("SQLite format 3\u0000".toByteArray(Charsets.US_ASCII)),
        )

        val reopened = SQLiteDatabase.openOrCreateDatabase(file, key, null, null, null)
        try {
            reopened.rawQuery("SELECT value FROM poc_probe WHERE id = 1", null).use { cursor ->
                assertTrue(cursor.moveToFirst())
                assertEquals("encrypted-round-trip", cursor.getString(0))
            }
        } finally {
            reopened.close()
        }

        val wrongKey = ByteArray(32).also(SecureRandom()::nextBytes)
        var wrongKeyRejected = false
        var wrongDatabase: SQLiteDatabase? = null
        try {
            wrongDatabase = SQLiteDatabase.openOrCreateDatabase(
                file, wrongKey, null, null, null
            )
            wrongDatabase.rawQuery("SELECT count(*) FROM sqlite_master", null).use { cursor ->
                cursor.moveToFirst()
            }
        } catch (_: SQLiteException) {
            wrongKeyRejected = true
        } finally {
            wrongDatabase?.close()
            SQLiteDatabase.deleteDatabase(file)
        }

        assertTrue("SQLCipher must reject a wrong database key", wrongKeyRejected)
    }
}
