package com.glafira.sqlcipherpoc;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteException;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import net.zetetic.database.DatabaseErrorHandler;
import net.zetetic.database.sqlcipher.SQLiteDatabase;

import org.junit.BeforeClass;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

@RunWith(AndroidJUnit4.class)
public final class SqlCipherCompatibilityTest {
    private static final byte[] TEST_KEY =
            "glafira-sqlcipher-poc-only-key-v1".getBytes(StandardCharsets.UTF_8);
    private static final byte[] WRONG_KEY =
            "glafira-sqlcipher-poc-wrong-key".getBytes(StandardCharsets.UTF_8);
    private static final String MARKER = "sqlcipher-poc-plaintext-marker";

    private static final DatabaseErrorHandler PRESERVE_ON_CORRUPTION =
            (database, exception) -> { throw exception; };

    @BeforeClass
    public static void loadNativeLibraryBeforeAnyDatabaseOperation() {
        System.loadLibrary("sqlcipher");
    }

    @Test
    public void encryptedDatabaseCanBeCreatedClosedAndReopened() {
        File file = databaseFile("lifecycle.db");
        deleteIfPresent(file);

        SQLiteDatabase database = open(file, TEST_KEY);
        database.execSQL("CREATE TABLE evidence (id INTEGER PRIMARY KEY, value TEXT NOT NULL)");
        database.execSQL("INSERT INTO evidence(value) VALUES (?)", new Object[]{MARKER});
        database.close();

        assertTrue(file.isFile());
        assertTrue(file.length() > 0L);
        assertFalse(fileContains(file, MARKER.getBytes(StandardCharsets.UTF_8)));

        database = open(file, TEST_KEY);
        try (Cursor cursor = database.rawQuery("SELECT value FROM evidence WHERE id=1", null)) {
            assertTrue(cursor.moveToFirst());
            assertEquals(MARKER, cursor.getString(0));
        } finally {
            database.close();
        }
    }

    @Test
    public void wrongKeyFailsWithoutDeletingOrReplacingOriginalDatabase() {
        File file = databaseFile("wrong-key.db");
        deleteIfPresent(file);
        createEvidenceDatabase(file);

        long originalLength = file.length();
        SQLiteDatabase wrongKeyDatabase = null;
        try {
            wrongKeyDatabase = open(file, WRONG_KEY);
            try (Cursor ignored = wrongKeyDatabase.rawQuery("SELECT value FROM evidence", null)) {
                fail("A wrong key must not read the encrypted database");
            }
        } catch (SQLiteException expected) {
            // Expected: SQLCipher must reject the wrong key.
        } finally {
            if (wrongKeyDatabase != null) {
                wrongKeyDatabase.close();
            }
        }
        assertTrue("Original encrypted database must remain present", file.isFile());
        assertEquals("Wrong-key failure must not replace the original file",
                originalLength, file.length());
    }

    @Test
    public void tamperFailsClosedAndPreservesTheOriginalFile() throws Exception {
        File file = databaseFile("tamper.db");
        deleteIfPresent(file);
        createEvidenceDatabase(file);

        long originalLength = file.length();
        assertTrue("Database must contain enough bytes to tamper", originalLength > 512L);
        try (RandomAccessFile randomAccess = new RandomAccessFile(file, "rw")) {
            randomAccess.seek(100L);
            int original = randomAccess.read();
            randomAccess.seek(100L);
            randomAccess.write(original ^ 0x01);
            randomAccess.getFD().sync();
        }

        long tamperedLength = file.length();
        SQLiteDatabase database = null;
        try {
            database = open(file, TEST_KEY);
            try (Cursor ignored = database.rawQuery("SELECT value FROM evidence", null)) {
                fail("Tampering with an authenticated database page must fail");
            }
        } catch (SQLiteException expected) {
            // Expected: authenticated page verification must reject the tampered file.
        } finally {
            if (database != null) {
                database.close();
            }
        }
        assertTrue("Tampered database must be preserved for diagnosis", file.isFile());
        assertEquals(tamperedLength, file.length());
        assertEquals(originalLength, tamperedLength);
    }

    private static void createEvidenceDatabase(File file) {
        SQLiteDatabase database = open(file, TEST_KEY);
        try {
            database.execSQL("CREATE TABLE evidence (id INTEGER PRIMARY KEY, value TEXT NOT NULL)");
            database.execSQL("INSERT INTO evidence(value) VALUES (?)", new Object[]{MARKER});
        } finally {
            database.close();
        }
    }

    private static SQLiteDatabase open(File file, byte[] key) {
        return SQLiteDatabase.openOrCreateDatabase(
                file, key, null, PRESERVE_ON_CORRUPTION, null);
    }

    private static File databaseFile(String name) {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        return new File(context.getCacheDir(), name);
    }

    private static void deleteIfPresent(File file) {
        if (file.exists() && !file.delete()) {
            throw new AssertionError("Could not remove stale POC database file");
        }
    }

    private static boolean fileContains(File file, byte[] needle) {
        try {
            byte[] haystack = java.nio.file.Files.readAllBytes(file.toPath());
            outer:
            for (int i = 0; i <= haystack.length - needle.length; i++) {
                for (int j = 0; j < needle.length; j++) {
                    if (haystack[i + j] != needle[j]) {
                        continue outer;
                    }
                }
                return true;
            }
            return false;
        } catch (Exception error) {
            throw new AssertionError("Could not inspect encrypted database bytes", error);
        }
    }
}
