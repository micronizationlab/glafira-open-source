package com.glafira.poc.sqlite3mc;
import android.content.Context;
import android.database.Cursor;
import org.sqlite.database.sqlite.SQLiteDatabase;
import org.sqlite.database.sqlite.SQLiteOpenHelper;
public final class Sqlite3McOpenHelper extends SQLiteOpenHelper {
 private final String key;
 public boolean onCreateCalled;
 public Sqlite3McOpenHelper(Context context, String path, String rawHexKey) {
  super(context, path, null, 1);
  if (rawHexKey == null || !rawHexKey.matches("[0-9a-fA-F]{64}")) throw new IllegalArgumentException("Expected 32-byte hex key");
  key = rawHexKey;
  setWriteAheadLoggingEnabled(true);
 }
 @Override public void onConfigure(SQLiteDatabase db) {
  db.execSQL("PRAGMA key = 'raw:hex:" + key + "'");
  Cursor c = db.rawQuery("SELECT count(*) FROM sqlite_master", null);
  try { if (!c.moveToFirst()) throw new IllegalStateException("sqlite_master validation failed"); }
  finally { c.close(); }
 }
 @Override public void onCreate(SQLiteDatabase db) {
  onCreateCalled = true;
  db.execSQL("CREATE TABLE secret_record (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)");
 }
 @Override public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
  throw new IllegalStateException("POC does not perform schema upgrades");
 }
}
