package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.Until;

import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(AndroidJUnit4.class)
public class PersistedStateSetupTest {
    private static final String PACKAGE = "com.glafira.mobile";

    @Test
    public void writeCounterBeforeWorkflowStopsTheAppProcess() throws Exception {
        UiDevice device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        context.getSharedPreferences("glafira_state", Context.MODE_PRIVATE)
            .edit()
            .clear()
            .putInt("counter", 0)
            .commit();

        device.pressHome();
        device.executeShellCommand("am start -W -n " + PACKAGE + "/.MainActivity");
        assertNotNull("Application did not render its main screen",
            device.wait(Until.findObject(By.text("GLAFIRA READY")), 10000));

        UiObject2 button = device.wait(
            Until.findObject(By.res(PACKAGE, "incrementButton")), 5000
        );
        assertNotNull("Increment control is missing", button);
        button.click();
        assertNotNull("Counter did not reach one",
            device.wait(Until.findObject(By.text("Counter: 1")), 5000));
    }
}
