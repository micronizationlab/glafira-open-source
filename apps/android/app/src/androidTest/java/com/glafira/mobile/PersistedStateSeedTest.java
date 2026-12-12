package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import android.content.Context;
import android.content.Intent;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.Until;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public class PersistedStateSeedTest {
    private static final String PACKAGE = "com.glafira.mobile";

    @Test public void seedPrivateNoteBeforeHostForceStop() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        context.deleteDatabase(PrivateNotesStore.DATABASE_NAME);
        Intent launch = context.getPackageManager().getLaunchIntentForPackage(PACKAGE);
        assertNotNull("Launcher activity is not registered for " + PACKAGE, launch);
        launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        InstrumentationRegistry.getInstrumentation().startActivitySync(launch);
        UiDevice device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
        device.waitForIdle();
        assertNotNull("Application did not render before seeding", device.wait(Until.findObject(By.desc("GLAFIRA READY")), 10000));
        UiObject2 create = device.wait(Until.findObject(By.res(PACKAGE, "newNoteButton")), 5000);
        assertNotNull("New note control was not rendered", create);
        create.click();
        device.waitForIdle();
        UiObject2 title = device.wait(Until.findObject(By.res(PACKAGE, "noteTitleInput")), 5000);
        assertNotNull("Note title input was not rendered", title);
        title.setText("Persisted private note");
        UiObject2 body = device.wait(Until.findObject(By.res(PACKAGE, "noteBodyInput")), 5000);
        assertNotNull("Note body input was not rendered", body);
        body.setText("Seeded before external force-stop.");
        UiObject2 save = device.wait(Until.findObject(By.res(PACKAGE, "saveNoteButton")), 5000);
        assertNotNull("Save note control was not rendered", save);
        save.click();
        device.waitForIdle();
        assertNotNull("Private note was not persisted before host force-stop",
            device.wait(Until.findObject(By.desc("Private note: Persisted private note")), 5000));
    }
}
