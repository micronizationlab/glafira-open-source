package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.Until;

import com.glafira.mobile.sync.OutboxStore;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.io.File;
import java.util.Arrays;
import java.util.List;

@RunWith(AndroidJUnit4.class)
public class AndroidSmokeInstrumentationTest {
    private UiDevice device;
    private ActivityScenario<MainActivity> activityScenario;

    @Before public void setUp() throws Exception {
        device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
        device.wakeUp();
        device.executeShellCommand("wm dismiss-keyguard");
        device.executeShellCommand("input keyevent 82");
        device.waitForIdle();
    }

    @After public void tearDown() throws Exception {
        if (activityScenario != null) { activityScenario.close(); activityScenario = null; }
        device.executeShellCommand("dumpsys battery reset");
    }

    private Context appContext() {
        return InstrumentationRegistry.getInstrumentation().getTargetContext();
    }

    private void resetState() {
        appContext().deleteDatabase(PrivateNotesStore.DATABASE_NAME);
    }

    private void launchAndAssertReady() {
        activityScenario = ActivityScenario.launch(MainActivity.class);
        assertTrue("Compose GLAFIRA title did not appear",
            device.wait(Until.hasObject(By.text("GLAFIRA READY")), 10000));
        device.waitForIdle();
        activityScenario.onActivity(activity -> {
            android.view.View decor = activity.getWindow().getDecorView();
            assertTrue("Main activity window is not visible", decor.getWindowVisibility() == android.view.View.VISIBLE);
            assertTrue("Main activity has no laid-out content", decor.getWidth() > 0 && decor.getHeight() > 0);
        });
    }

    private void createNote(String title, String body) {
        UiObject2 create = device.wait(Until.findObject(By.text("New note")), 5000);
        assertNotNull("Compose New note action is missing", create);
        create.click();
        List<UiObject2> fields = device.wait(Until.findObjects(By.clazz("android.widget.EditText")), 5000);
        assertNotNull("Compose note editor fields are missing", fields);
        assertTrue("Compose note editor must expose title and body fields", fields.size() >= 2);
        fields.get(0).setText(title);
        fields.get(1).setText(body);
        UiObject2 save = device.wait(Until.findObject(By.text("Save note")), 5000);
        assertNotNull("Compose Save note action is missing", save);
        save.click();
        assertTrue("Saved note title was not rendered",
            device.wait(Until.hasObject(By.text(title)), 5000));
    }

    @Test public void appRemainsResponsiveAtSimulatedFivePercentBattery() throws Exception {
        resetState();
        device.executeShellCommand("dumpsys battery unplug");
        device.executeShellCommand("dumpsys battery set level 5");
        device.executeShellCommand("dumpsys battery set status 3");
        assertTrue("Emulator did not enter the 5% battery state",
            device.executeShellCommand("dumpsys battery").contains("level: 5"));
        launchAndAssertReady();
        createNote("Battery test", "Local note remains usable.");
    }

    @Test public void launchRendersFirstFrame() throws Exception {
        resetState();
        launchAndAssertReady();
        File screenshot = new File(appContext().getCacheDir(), "glafira-first-frame.png");
        assertTrue("Could not capture the first rendered frame", device.takeScreenshot(screenshot));
        Bitmap bitmap = BitmapFactory.decodeFile(screenshot.getAbsolutePath());
        assertNotNull("First-frame screenshot could not be decoded", bitmap);
        assertTrue("First-frame screenshot is empty", bitmap.getWidth() > 0 && bitmap.getHeight() > 0);
        bitmap.recycle();
        assertTrue("Could not remove first-frame screenshot", screenshot.delete());
    }

    @Test public void privateNotesRemainOutsideOutboxAndNetworkPermissions() throws Exception {
        resetState();
        appContext().deleteDatabase(OutboxStore.DEFAULT_DATABASE_NAME);
        launchAndAssertReady();
        createNote("Local only", "This note is not a shared operation.");
        assertTrue("Private note must not create or write an outbox database",
            !Arrays.asList(appContext().databaseList()).contains(OutboxStore.DEFAULT_DATABASE_NAME));
        try {
            android.content.pm.PackageInfo packageInfo = appContext().getPackageManager()
                .getPackageInfo(appContext().getPackageName(), PackageManager.GET_PERMISSIONS);
            String[] permissions = packageInfo.requestedPermissions == null
                ? new String[0] : packageInfo.requestedPermissions;
            assertTrue("Bridge transport must declare Internet permission",
                Arrays.asList(permissions).contains("android.permission.INTERNET"));
        } catch (PackageManager.NameNotFoundException error) {
            throw new AssertionError("Target application package could not be inspected", error);
        }
    }

    @Test public void storeOrdersByUpdateTimeAndPreservesCreationTime() {
        resetState();
        PrivateNotesStore store = new PrivateNotesStore(appContext());
        try {
            long firstId = store.createNote("First", "one");
            long secondId = store.createNote("Second", "two");
            java.util.List<PrivateNote> initial = store.listNotes();
            assertTrue("Newest note should be listed first", initial.get(0).getId() == secondId);
            long originalCreatedAt = initial.get(1).getCreatedAt();
            android.os.SystemClock.sleep(3);
            store.updateNote(firstId, "First updated", "one changed");
            java.util.List<PrivateNote> updated = store.listNotes();
            assertTrue("Updated note should move to the top", updated.get(0).getId() == firstId);
            assertTrue("Editing must preserve creation time", updated.get(0).getCreatedAt() == originalCreatedAt);
            assertTrue("Update time must not precede creation time",
                updated.get(0).getUpdatedAt() >= updated.get(0).getCreatedAt());
            store.deleteNote(secondId);
            assertTrue("Delete must remove the selected note", store.listNotes().size() == 1);
        } finally {
            store.close();
        }
    }

    @Test public void notesSurviveActivityRecreation() throws Exception {
        resetState();
        launchAndAssertReady();
        createNote("Survives recreation", "Stored only on this device.");
        activityScenario.recreate();
        assertTrue("Compose note did not survive Activity recreation",
            device.wait(Until.hasObject(By.text("Survives recreation")), 10000));
    }
}
