package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import android.content.Intent;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.Until;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public class PersistedStateVerifyTest {
    private static final String PACKAGE = "com.glafira.mobile";

    @Test public void privateNoteSurvivesExternalForceStopAndFreshInstrumentationRun() throws Exception {
        UiDevice device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
        Intent launch = InstrumentationRegistry.getInstrumentation().getTargetContext()
            .getPackageManager().getLaunchIntentForPackage(PACKAGE);
        assertNotNull("Launcher activity is not registered for " + PACKAGE, launch);
        launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        InstrumentationRegistry.getInstrumentation().startActivitySync(launch);
        device.waitForIdle();
        assertNotNull("Application did not render after external force-stop",
            device.wait(Until.findObject(By.desc("GLAFIRA READY")), 10000));
        device.waitForIdle();
        assertNotNull("Device-local private note was not restored after external force-stop",
            device.wait(Until.findObject(By.desc("Private note: Persisted private note")), 5000));
    }
}
