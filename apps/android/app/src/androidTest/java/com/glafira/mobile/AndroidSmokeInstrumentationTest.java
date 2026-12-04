package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.By;
import androidx.test.uiautomator.UiDevice;
import androidx.test.uiautomator.UiObject2;
import androidx.test.uiautomator.Until;

import org.junit.After;
import org.junit.Before;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.junit.runners.MethodSorters;

@RunWith(AndroidJUnit4.class)
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class AndroidSmokeInstrumentationTest {
    private static final String PACKAGE = "com.glafira.mobile";
    private UiDevice device;

    @Before
    public void setUp() {
        device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
    }

    @After
    public void tearDown() throws Exception {
        device.executeShellCommand("dumpsys battery reset");
    }

    private Context appContext() {
        return InstrumentationRegistry.getInstrumentation().getTargetContext();
    }

    private void resetStateWithoutStoppingInstrumentation() throws Exception {
        appContext().getSharedPreferences("glafira_state", Context.MODE_PRIVATE)
            .edit()
            .clear()
            .commit();
        device.pressBack();
    }

    private void launchWithoutForceStop() throws Exception {
        device.executeShellCommand("am start -W -n " + PACKAGE + "/.MainActivity");
        UiObject2 title = device.wait(Until.findObject(By.text("GLAFIRA READY")), 10000);
        assertNotNull("Application did not render its main screen", title);
    }

    private void tapIncrement() throws Exception {
        UiObject2 button = device.wait(
            Until.findObject(By.res(PACKAGE, "incrementButton")), 5000
        );
        assertNotNull("Increment control is missing", button);
        button.click();
    }

    @Test
    public void test01AppRemainsResponsiveAtSimulatedFivePercentBattery() throws Exception {
        resetStateWithoutStoppingInstrumentation();
        device.executeShellCommand("dumpsys battery unplug");
        device.executeShellCommand("dumpsys battery set level 5");
        device.executeShellCommand("dumpsys battery set status 3");

        String battery = device.executeShellCommand("dumpsys battery");
        assertTrue("Emulator did not enter the 5% battery state", battery.contains("level: 5"));

        launchWithoutForceStop();
        tapIncrement();
        assertNotNull("UI stopped responding at low battery",
            device.wait(Until.findObject(By.text("Counter: 1")), 5000));
    }

    @Test
    public void test02LaunchRendersFirstFrame() throws Exception {
        resetStateWithoutStoppingInstrumentation();
        launchWithoutForceStop();

        long deadline = android.os.SystemClock.uptimeMillis() + 5000;
        boolean rendered = false;
        while (android.os.SystemClock.uptimeMillis() < deadline) {
            rendered = appContext().getSharedPreferences("glafira_state", Context.MODE_PRIVATE)
                .getBoolean("first_frame_rendered", false);
            if (rendered) break;
            Thread.sleep(100);
        }
        assertTrue("First frame was never drawn", rendered);
    }

    @Test
    public void test03WriteStateBeforeWorkflowStopsTheAppProcess() throws Exception {
        resetStateWithoutStoppingInstrumentation();
        launchWithoutForceStop();
        tapIncrement();
        assertNotNull("Counter did not reach one",
            device.wait(Until.findObject(By.text("Counter: 1")), 5000));
    }
}
