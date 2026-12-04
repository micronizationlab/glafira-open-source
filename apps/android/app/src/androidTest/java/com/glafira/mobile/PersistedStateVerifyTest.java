package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;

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
public class PersistedStateVerifyTest {
    private static final String PACKAGE = "com.glafira.mobile";

    private void launch(UiDevice device) throws Exception {
        Intent launchIntent = InstrumentationRegistry.getInstrumentation()
            .getTargetContext().getPackageManager().getLaunchIntentForPackage(PACKAGE);
        assertNotNull("Launcher activity is not registered for " + PACKAGE, launchIntent);
        launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        InstrumentationRegistry.getInstrumentation().startActivitySync(launchIntent);
        assertNotNull("Application did not render after launch",
            device.wait(Until.findObject(By.desc("GLAFIRA READY")), 10000));
    }

    @Test
    public void counterSurvivesExternalForceStopAndFreshInstrumentationRun() throws Exception {
        UiDevice device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
        device.pressHome();

        // Seed a known value on this same emulator before testing process-death recovery.
        device.executeShellCommand("pm clear " + PACKAGE);
        launch(device);
        UiObject2 increment = device.wait(Until.findObject(By.text("Increment")), 5000);
        assertNotNull("Increment control was not rendered", increment);
        increment.click();
        assertNotNull("Counter value was not written before force-stop",
            device.wait(Until.findObject(By.text("Counter: 1")), 5000));

        device.executeShellCommand("am force-stop " + PACKAGE);
        launch(device);
        assertNotNull("Persisted state was not restored after force-stop",
            device.wait(Until.findObject(By.text("Counter: 1")), 5000));
    }
}
