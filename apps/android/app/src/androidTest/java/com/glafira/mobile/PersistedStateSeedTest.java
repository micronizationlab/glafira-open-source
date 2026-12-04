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

    @Test
    public void seedCounterBeforeHostForceStop() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        context.getSharedPreferences("glafira_state", Context.MODE_PRIVATE).edit().clear().commit();

        Intent launchIntent = context.getPackageManager().getLaunchIntentForPackage(PACKAGE);
        assertNotNull("Launcher activity is not registered for " + PACKAGE, launchIntent);
        launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        InstrumentationRegistry.getInstrumentation().startActivitySync(launchIntent);

        UiDevice device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
        assertNotNull("Application did not render before seeding",
            device.wait(Until.findObject(By.desc("GLAFIRA READY")), 10000));
        UiObject2 increment = device.wait(Until.findObject(By.text("Increment")), 5000);
        assertNotNull("Increment control was not rendered", increment);
        increment.click();
        assertNotNull("Counter value was not persisted before host force-stop",
            device.wait(Until.findObject(By.text("Counter: 1")), 5000));
    }
}
