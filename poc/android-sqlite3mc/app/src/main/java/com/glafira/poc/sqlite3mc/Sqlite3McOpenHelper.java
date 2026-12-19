package com.glafira.poc.sqlite3mc;

import android.content.Context;
import android.database.Cursor;
import org.sqlite.database.DatabaseErrorHandler;
import org.sqlite.database.sqlite.SQLiteDatabase;
import java.io.File;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

/**
 * Isolated POC database opener.
 *
 * The key is supplied in the SQLite URI at open time. Do not use PRAGMA key
 * together with Android WAL: WAL enables a connection pool and a PRAGMA only
 * configures one physical connection.
 */
public final class Sqlite3McOpenHelper implements AutoCloseable {
    private static final int OPEN_FLAGS =
            SQLiteDatabase.OPEN_READWRITE | SQLiteDatabase.CREATE_IF_NECESSARY;

    private static final DatabaseErrorHandler PRESERVE_DATABASE_ON_CORRUPTION =
            db -> {
                // Intentionally do not delete, replace, or recreate a corrupt file.
            };

    private static final ConcurrentMap<String, ReentrantLock> OPEN_LOCKS = new ConcurrentHashMap<>();

    private final String path;
    private final String key;
    private SQLiteDatabase database;
    public boolean onCreateCalled;

    public Sqlite3McOpenHelper(Context context, String path, String rawHexKey) {
        if (context == null) throw new IllegalArgumentException("Context is required");
        if (path == null || path.isEmpty()) throw new IllegalArgumentException("Database path is required");
        if (rawHexKey == null || !rawHexKey.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException("Expected 32-byte hex key");
        }
        this.path = path;
        this.key = rawHexKey;
    }

    private static boolean hasSecretRecordTable(SQLiteDatabase db) {
        Cursor cursor = db.rawQuery(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='secret_record' LIMIT 1",
                null);
        try {
            return cursor.moveToFirst();
        } finally {
            cursor.close();
        }
    }

    private synchronized SQLiteDatabase open() {
        if (database != null && database.isOpen()) return database;
        File file = new File(path);
        String lockKey = file.getAbsoluteFile().toPath().normalize().toString();
        ReentrantLock openLock = OPEN_LOCKS.computeIfAbsent(lockKey, ignored -> new ReentrantLock());
        openLock.lock();
        try {
            if (database != null && database.isOpen()) return database;
            String databaseUri = file.toURI().toString() + "?hexkey=" + key;
            SQLiteDatabase opened = SQLiteDatabase.openDatabase(
                    databaseUri, null, OPEN_FLAGS, PRESERVE_DATABASE_ON_CORRUPTION);
            try {
                // File existence is not schema state: a crash may leave an empty file.
                // Serialize first-open work across helper instances in this process;
                // IF NOT EXISTS makes retries safe after interrupted initialization.
                boolean schemaExisted = hasSecretRecordTable(opened);
                opened.execSQL(
                        "CREATE TABLE IF NOT EXISTS secret_record " +
                        "(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)");
                onCreateCalled = !schemaExisted;
                if (!opened.enableWriteAheadLogging()) {
                    throw new IllegalStateException("SQLite3MC WAL could not be enabled");
                }
                database = opened;
                return opened;
            } catch (RuntimeException error) {
                opened.close();
                throw error;
            }
        } finally {
            openLock.unlock();
        }
    }

    public SQLiteDatabase getWritableDatabase() { return open(); }
    public SQLiteDatabase getReadableDatabase() { return open(); }

    @Override
    public synchronized void close() {
        if (database != null) { database.close(); database = null; }
    }
}
