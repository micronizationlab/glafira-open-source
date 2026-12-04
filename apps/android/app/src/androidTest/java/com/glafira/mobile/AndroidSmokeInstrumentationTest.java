package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Rect;

import java.io.File;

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
        assertTrue("Could not reset test preferences",
            appContext().getSharedPreferences("glafira_state", Context.MODE_PRIVATE)
                .edit()
                .clear()
                .commit());
        device.pressBack();
    }

    private UiObject2 launchWithoutForceStop() throws Exception {
        device.pressHome();
        Intent launchIntent = appContext().getPackageManager().getLaunchIntentForPackage(PACKAGE);
        assertNotNull("Launcher activity is not registered for " + PACKAGE, launchIntent);
        launchIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);

        // Launch through ActivityManager, as a real launcher does. Instrumentation's
        // startActivitySync can return before the emulator exposes the app window to
        // UiAutomator, making a package-node assertion fail even when the activity
        // is starting normally.
        String launchResult = device.executeShellCommand(
            "am start -W -n " + PACKAGE + "/.MainActivity"
        );
        assertTrue("ActivityManager did not launch GLAFIRA: " + launchResult,
            launchResult.contains("Status: ok"));

        UiObject2 title = device.wait(Until.findObject(By.desc("GLAFIRA READY")), 15000);
        if (title == null) {
            title = device.wait(Until.findObject(By.text("GLAFIRA READY")), 3000);
        }
        assertNotNull("Application did not render its main screen", title);
        return title;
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
        UiObject2 title = launchWithoutForceStop();
        device.waitForIdle();

        File screenshot = new File(appContext().getCacheDir(), "glafira-first-frame.png");
        assertTrue("Could not capture the first rendered frame", device.takeScreenshot(screenshot));
        Bitmap bitmap = BitmapFactory.decodeFile(screenshot.getAbsolutePath());
        assertNotNull("First-frame screenshot could not be decoded", bitmap);

        Rect bounds = title.getVisibleBounds();
        int left = Math.max(0, bounds.left);
        int top = Math.max(0, bounds.top);
        int right = Math.min(bitmap.getWidth(), bounds.right);
        int bottom = Math.min(bitmap.getHeight(), bounds.bottom);
        assertTrue("Title is outside the captured screen", right > left && bottom > top);

        int firstColor = bitmap.getPixel(left, top);
        boolean visiblePixelsDiffer = false;
        for (int y = top; y < bottom && !visiblePixelsDiffer; y++) {
            for (int x = left; x < right; x++) {
                if (bitmap.getPixel(x, y) != firstColor) {
                    visiblePixelsDiffer = true;
                    break;
                }
            }
        }
        bitmap.recycle();
        assertTrue("Title region contains no rendered text pixels", visiblePixelsDiffer);
        assertTrue("Could not remove first-frame screenshot", screenshot.delete());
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
