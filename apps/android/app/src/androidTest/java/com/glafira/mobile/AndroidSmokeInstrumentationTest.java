package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Rect;
import android.view.View;
import android.view.ViewGroup;
import android.widget.EditText;
import android.widget.TextView;

import java.io.File;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.Until;

import com.glafira.mobile.sync.OutboxStore;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;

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

    private Context appContext() { return InstrumentationRegistry.getInstrumentation().getTargetContext(); }
    private void resetState() { appContext().deleteDatabase(PrivateNotesStore.DATABASE_NAME); }

    private View findReadyTitle(View view) {
        CharSequence description = view.getContentDescription();
        if (description != null && "GLAFIRA READY".contentEquals(description)) return view;
        if (view instanceof TextView && "GLAFIRA READY".contentEquals(((TextView) view).getText())) return view;
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int i = 0; i < group.getChildCount(); i++) {
                View found = findReadyTitle(group.getChildAt(i));
                if (found != null) return found;
            }
        }
        return null;
    }

    private void launchAndAssertReady() {
        activityScenario = ActivityScenario.launch(MainActivity.class);
        assertTrue("GLAFIRA title did not appear on the foreground screen",
            device.wait(Until.hasObject(By.text("GLAFIRA READY")), 5000));
        device.waitForIdle();
        activityScenario.onActivity(activity -> {
            View decor = activity.getWindow().getDecorView();
            assertTrue("Main activity window is not visible",
                decor.getWindowVisibility() == View.VISIBLE);
            View title = findReadyTitle(decor);
            assertNotNull("Application did not render its main screen", title);
            Rect visibleTitle = new Rect();
            assertTrue("GLAFIRA title is not actually visible on screen",
                title.isShown() && title.getGlobalVisibleRect(visibleTitle) && !visibleTitle.isEmpty());
            assertTrue("Main activity has no laid-out content", decor.getWidth() > 0 && decor.getHeight() > 0);
        });
    }

    private void createNote(String title, String body) {
        activityScenario.onActivity(activity -> {
            activity.findViewById(R.id.newNoteButton).performClick();
            ((EditText) activity.findViewById(R.id.noteTitleInput)).setText(title);
            ((EditText) activity.findViewById(R.id.noteBodyInput)).setText(body);
            activity.findViewById(R.id.saveNoteButton).performClick();
            assertNotNull("Saved note was not rendered", activity.findViewById(R.id.noteItem));
        });
    }

    @Test public void appRemainsResponsiveAtSimulatedFivePercentBattery() throws Exception {
        resetState();
        device.executeShellCommand("dumpsys battery unplug");
        device.executeShellCommand("dumpsys battery set level 5");
        device.executeShellCommand("dumpsys battery set status 3");
        assertTrue("Emulator did not enter the 5% battery state", device.executeShellCommand("dumpsys battery").contains("level: 5"));
        launchAndAssertReady();
        createNote("Battery test", "Local note remains usable.");
    }

    @Test public void launchRendersFirstFrame() throws Exception {
        resetState(); launchAndAssertReady();
        File screenshot = new File(appContext().getCacheDir(), "glafira-first-frame.png");
        assertTrue("Could not capture the first rendered frame", device.takeScreenshot(screenshot));
        Bitmap bitmap = BitmapFactory.decodeFile(screenshot.getAbsolutePath());
        assertNotNull("First-frame screenshot could not be decoded", bitmap);
        activityScenario.onActivity(activity -> {
            View title = findReadyTitle(activity.getWindow().getDecorView());
            assertNotNull("Rendered title view is missing", title);
            assertTrue("Title view is not visible", title.isShown());
            assertTrue("Title view has no rendered layout", title.getWidth() > 0 && title.getHeight() > 0);
        });
        final int[] titleLocation = new int[2];
        final int[] titleSize = new int[2];
        activityScenario.onActivity(activity -> {
            View title = findReadyTitle(activity.getWindow().getDecorView());
            assertNotNull("Rendered title view is missing", title);
            title.getLocationOnScreen(titleLocation);
            titleSize[0] = title.getWidth();
            titleSize[1] = title.getHeight();
        });
        int pixels = 0;
        int left = Math.max(0, titleLocation[0]);
        int top = Math.max(0, titleLocation[1]);
        int right = Math.min(bitmap.getWidth(), titleLocation[0] + titleSize[0]);
        int bottom = Math.min(bitmap.getHeight(), titleLocation[1] + titleSize[1]);
        for (int y = top; y < bottom; y++) for (int x = left; x < right; x++) {
            int pixel = bitmap.getPixel(x, y);
            if (Math.abs(android.graphics.Color.red(pixel) - 24) <= 35
                && Math.abs(android.graphics.Color.green(pixel) - 75) <= 35
                && Math.abs(android.graphics.Color.blue(pixel) - 49) <= 35) pixels++;
        }
        bitmap.recycle();
        assertTrue("First frame contains no visible GLAFIRA title pixels", pixels >= 4);
        assertTrue("Could not remove first-frame screenshot", screenshot.delete());
    }

    @Test public void notesSupportCreateEditDeleteAndValidation() {
        resetState(); launchAndAssertReady();
        activityScenario.onActivity(activity -> {
            assertNotNull(activity.findViewById(R.id.notesEmptyState));
            activity.findViewById(R.id.newNoteButton).performClick();
            EditText title = activity.findViewById(R.id.noteTitleInput);
            title.setText("   ");
            activity.findViewById(R.id.saveNoteButton).performClick();
            assertNotNull("Blank title must keep editor open", activity.findViewById(R.id.noteTitleInput));
            title.setText(new String(new char[201]).replace('\0', 'x'));
            activity.findViewById(R.id.saveNoteButton).performClick();
            assertNotNull("Overlong title must keep editor open", activity.findViewById(R.id.noteTitleInput));
            title.setText("First note");
            EditText body = activity.findViewById(R.id.noteBodyInput);
            body.setText(new String(new char[10001]).replace('\0', 'x'));
            activity.findViewById(R.id.saveNoteButton).performClick();
            assertNotNull("Overlong body must keep editor open", activity.findViewById(R.id.noteBodyInput));
            body.setText("Original body");
            activity.findViewById(R.id.saveNoteButton).performClick();
            activity.findViewById(R.id.noteItem).performClick();
            ((EditText) activity.findViewById(R.id.noteTitleInput)).setText("Edited note");
            activity.findViewById(R.id.saveNoteButton).performClick();
            activity.findViewById(R.id.noteItem).performClick();
            activity.findViewById(R.id.deleteNoteButton).performClick();
        });
        device.waitForIdle();
        assertTrue("Delete confirmation dialog was not shown", device.wait(Until.hasObject(By.text("Delete note?")), 3000));
        UiObject2 deleteConfirmation = device.wait(Until.findObject(By.res("android:id/button1")), 3000);
        assertNotNull("Delete confirmation positive action was not rendered", deleteConfirmation);
        assertTrue(
            "Delete confirmation positive action must be labelled Delete",
            deleteConfirmation.getText() != null
                && "Delete".equalsIgnoreCase(deleteConfirmation.getText().trim())
        );
        deleteConfirmation.click();
        device.waitForIdle();
        activityScenario.onActivity(activity -> assertNotNull(
            "Empty state should return after deleting the last note", activity.findViewById(R.id.notesEmptyState)));
    }

    @Test public void privateNotesRemainOutsideOutboxAndNetworkPermissions() {
        resetState();
        appContext().deleteDatabase(OutboxStore.DEFAULT_DATABASE_NAME);
        launchAndAssertReady();
        createNote("Local only", "This note is not a shared operation.");
        assertTrue("Private note must not create or write an outbox database",
            !java.util.Arrays.asList(appContext().databaseList()).contains(OutboxStore.DEFAULT_DATABASE_NAME));
        try {
            android.content.pm.PackageInfo packageInfo = appContext().getPackageManager()
                .getPackageInfo(appContext().getPackageName(), PackageManager.GET_PERMISSIONS);
            String[] permissions = packageInfo.requestedPermissions == null
                ? new String[0] : packageInfo.requestedPermissions;
            assertTrue("Bridge transport must declare Internet permission",
                java.util.Arrays.asList(permissions).contains("android.permission.INTERNET"));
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

    @Test public void notesSurviveActivityRecreation() {
        resetState(); launchAndAssertReady(); createNote("Survives recreation", "Stored only on this device.");
        activityScenario.recreate();
        activityScenario.onActivity(activity -> {
            assertNotNull("Private note did not survive Activity recreation", activity.findViewById(R.id.noteItem));
            assertTrue("Stored note title is missing",
                ((android.widget.Button) activity.findViewById(R.id.noteItem)).getText().toString().contains("Survives recreation"));
        });
    }
}
