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
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.AtomicInteger;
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
  catch(SQLException expected){}finally{wrong.close();}
  assertTrue(f.isFile());assertArrayEquals(before,digest(f));assertFalse(wrong.onCreateCalled);
 }
 @Test public void tamperedPageFailsClosedWithoutReplacement()throws Exception{
  File f=file("tamper.db");f.delete();String key=randomKey();Sqlite3McOpenHelper good=helper(f,key);SQLiteDatabase db=good.getWritableDatabase();
  byte[] payloadBytes=new byte[16*1024];new SecureRandom().nextBytes(payloadBytes);
  StringBuilder payload=new StringBuilder(payloadBytes.length*2);
  for(byte value:payloadBytes)payload.append(String.format(Locale.ROOT,"%02x",value&0xff));
  db.execSQL("INSERT INTO secret_record(payload) VALUES (?)",new Object[]{payload.toString()});
  Cursor checkpoint=db.rawQuery("PRAGMA wal_checkpoint(FULL)",null);
  try{assertTrue(checkpoint.moveToFirst());assertEquals(0,checkpoint.getInt(0));}finally{checkpoint.close();}
  int pageSize=Integer.parseInt(scalar(db,"PRAGMA page_size"));
  int pageCount=Integer.parseInt(scalar(db,"PRAGMA page_count"));
  assertTrue(pageCount>=3);db.close();good.close();
  byte[] bytes=Files.readAllBytes(f.toPath());assertTrue(bytes.length>=pageSize*pageCount);
  int tamperOffset=(pageCount-1)*pageSize+(pageSize/2);bytes[tamperOffset]^=0x40;Files.write(f.toPath(),bytes);
  byte[] damagedBytes=Files.readAllBytes(f.toPath());Sqlite3McOpenHelper damaged=helper(f,key);
  try{SQLiteDatabase rejected=damaged.getReadableDatabase();try{scalar(rejected,"SELECT payload FROM secret_record");fail("tampered page accepted");}finally{rejected.close();}}
  catch(SQLException expected){}finally{damaged.close();}
  assertArrayEquals(damagedBytes,Files.readAllBytes(f.toPath()));assertFalse(damaged.onCreateCalled);
 }

 @Test public void existingEmptyFileStillInitializesSchema()throws Exception{
  File f=file("interrupted-init.db");f.delete();assertTrue(f.createNewFile());String key=randomKey();
  Sqlite3McOpenHelper h=helper(f,key);SQLiteDatabase db=h.getWritableDatabase();
  assertTrue(h.onCreateCalled);db.execSQL("INSERT INTO secret_record(payload) VALUES ('recovered-schema')");
  db.close();h.close();Sqlite3McOpenHelper reopened=helper(f,key);SQLiteDatabase read=reopened.getReadableDatabase();
  assertEquals("recovered-schema",scalar(read,"SELECT payload FROM secret_record"));read.close();reopened.close();
 }
 @Test public void concurrentHelpersInitializeNewSchemaIdempotently()throws Exception{
  File f=file("concurrent-open.db");f.delete();String key=randomKey();
  CountDownLatch ready=new CountDownLatch(2);CountDownLatch start=new CountDownLatch(1);
  AtomicReference<Throwable> failure=new AtomicReference<>();AtomicInteger schemaCreators=new AtomicInteger();
  Runnable openAndCheck=()->{
   Sqlite3McOpenHelper h=helper(f,key);
   try{
    ready.countDown();if(!start.await(10,TimeUnit.SECONDS))throw new AssertionError("start gate timed out");
    SQLiteDatabase db=h.getWritableDatabase();
    if(h.onCreateCalled)schemaCreators.incrementAndGet();
    try{
     android.database.Cursor cursor=db.rawQuery("SELECT 1 FROM sqlite_master WHERE type='table' AND name='secret_record'",null);
     try{assertTrue(cursor.moveToFirst());}finally{cursor.close();}
    }finally{db.close();}
   }catch(Throwable error){failure.compareAndSet(null,error);}finally{h.close();}
  };
  Thread first=new Thread(openAndCheck,"sqlite3mc-open-1");Thread second=new Thread(openAndCheck,"sqlite3mc-open-2");
  first.start();second.start();assertTrue(ready.await(10,TimeUnit.SECONDS));start.countDown();
  first.join(15000);second.join(15000);assertFalse(first.isAlive());assertFalse(second.isAlive());
  if(failure.get()!=null)throw new AssertionError("concurrent open failed",failure.get());
  assertEquals(1,schemaCreators.get());
  Sqlite3McOpenHelper verify=helper(f,key);SQLiteDatabase read=verify.getWritableDatabase();
  read.execSQL("INSERT INTO secret_record(payload) VALUES ('after-open')");
  assertEquals("1",scalar(read,"SELECT count(*) FROM secret_record"));read.close();verify.close();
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
