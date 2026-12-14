package com.glafira.poc.sqlite3mc;
import static org.junit.Assert.*;
import android.content.Context;
import android.database.Cursor;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Locale;
import java.util.Arrays;
import org.junit.BeforeClass;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.sqlite.database.sqlite.SQLiteDatabase;
import org.sqlite.database.SQLException;

@RunWith(AndroidJUnit4.class)
public final class Sqlite3McEncryptionTest {
 @BeforeClass public static void loadNativeFirst(){ System.loadLibrary("sqliteX"); }
 private Context context(){ return InstrumentationRegistry.getInstrumentation().getTargetContext(); }
 private File file(String name){ return new File(context().getFilesDir(),name); }
 private Sqlite3McOpenHelper helper(File f,String key){ return new Sqlite3McOpenHelper(context(),f.getAbsolutePath(),key); }
 private static String randomKey() {
  byte[] bytes = new byte[32];
  new SecureRandom().nextBytes(bytes);
  StringBuilder hex = new StringBuilder(64);
  for (byte value : bytes) hex.append(String.format(Locale.ROOT, "%02x", value & 0xff));
  return hex.toString();
 }
 private static byte[] digest(File f)throws Exception{return MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(f.toPath()));}
 private static String scalar(SQLiteDatabase db,String sql){
  Cursor c=db.rawQuery(sql,null); try{assertTrue(c.moveToFirst());return c.getString(0);}finally{c.close();}
 }
 @Test public void encryptedRoundTripUsesAuthenticatedDefaultCipher()throws Exception{
  File f=file("roundtrip.db");f.delete();String key=randomKey();Sqlite3McOpenHelper h=helper(f,key);SQLiteDatabase db=h.getWritableDatabase();
  assertEquals("chacha20",scalar(db,"PRAGMA cipher"));
  db.execSQL("INSERT INTO secret_record(payload) VALUES (?)",new Object[]{"private-payload"});db.close();h.close();
  byte[] header=Arrays.copyOf(Files.readAllBytes(f.toPath()),16);
  assertFalse(Arrays.equals(header,new byte[]{'S','Q','L','i','t','e',' ','f','o','r','m','a','t',' ','3',0}));
  Sqlite3McOpenHelper reopened=helper(f,key);SQLiteDatabase read=reopened.getReadableDatabase();
  assertEquals("private-payload",scalar(read,"SELECT payload FROM secret_record WHERE id=1"));read.close();reopened.close();
 }
 @Test public void wrongKeyFailsClosedAndPreservesOriginal()throws Exception{
  File f=file("wrong-key.db");f.delete();String key=randomKey();String wrongKey=randomKey();Sqlite3McOpenHelper good=helper(f,key);SQLiteDatabase db=good.getWritableDatabase();
  db.execSQL("INSERT INTO secret_record(payload) VALUES ('preserve-me')");db.close();good.close();byte[] before=digest(f);
  Sqlite3McOpenHelper wrong=helper(f,wrongKey);
  try{SQLiteDatabase rejected=wrong.getReadableDatabase();try{scalar(rejected,"SELECT payload FROM secret_record");fail("wrong key accepted");}finally{rejected.close();}}
  catch(SQLiteException expected){}finally{wrong.close();}
  assertTrue(f.isFile());assertArrayEquals(before,digest(f));assertFalse(wrong.onCreateCalled);
 }
 @Test public void tamperedPageFailsClosedWithoutReplacement()throws Exception{
  File f=file("tamper.db");f.delete();String key=randomKey();Sqlite3McOpenHelper good=helper(f,key);SQLiteDatabase db=good.getWritableDatabase();
  db.execSQL("INSERT INTO secret_record(payload) VALUES ('tamper-detection')");db.close();good.close();
  byte[] bytes=Files.readAllBytes(f.toPath());assertTrue(bytes.length>=4096);bytes[2048]^=0x40;Files.write(f.toPath(),bytes);
  byte[] damagedBytes=Files.readAllBytes(f.toPath());Sqlite3McOpenHelper damaged=helper(f,key);
  try{SQLiteDatabase rejected=damaged.getReadableDatabase();try{scalar(rejected,"SELECT payload FROM secret_record");fail("tampered page accepted");}finally{rejected.close();}}
  catch(SQLiteException expected){}finally{damaged.close();}
  assertArrayEquals(damagedBytes,Files.readAllBytes(f.toPath()));assertFalse(damaged.onCreateCalled);
 }
 @Test public void transactionsWalCheckpointAndCursorsWork()throws Exception{
  File f=file("wal.db");f.delete();String key=randomKey();Sqlite3McOpenHelper h=helper(f,key);SQLiteDatabase db=h.getWritableDatabase();
  db.beginTransaction();try{db.execSQL("INSERT INTO secret_record(payload) VALUES ('rollback')");}finally{db.endTransaction();}
  assertEquals("0",scalar(db,"SELECT count(*) FROM secret_record"));
  db.beginTransaction();try{db.execSQL("INSERT INTO secret_record(payload) VALUES ('committed')");db.setTransactionSuccessful();}finally{db.endTransaction();}
  Cursor checkpoint=db.rawQuery("PRAGMA wal_checkpoint(FULL)",null);try{assertTrue(checkpoint.moveToFirst());}finally{checkpoint.close();}
  db.close();h.close();Sqlite3McOpenHelper reopened=helper(f,key);SQLiteDatabase read=reopened.getReadableDatabase();
  assertEquals("committed",scalar(read,"SELECT payload FROM secret_record"));read.close();reopened.close();
 }
}
