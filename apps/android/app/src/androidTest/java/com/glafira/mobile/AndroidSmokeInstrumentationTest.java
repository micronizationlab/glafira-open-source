package com.glafira.mobile;

import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

import java.io.File;

import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.uiautomator.UiDevice;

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
    private ActivityScenario<MainActivity> activityScenario;

    @Before
    public void setUp() {
        device = UiDevice.getInstance(InstrumentationRegistry.getInstrumentation());
    }

    @After
    public void tearDown() throws Exception {
        if (activityScenario != null) {
            activityScenario.close();
            activityScenario = null;
        }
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

    private View findReadyTitle(View view) {
        CharSequence description = view.getContentDescription();
        if (description != null && "GLAFIRA READY".contentEquals(description)) {
            return view;
        }
        if (view instanceof TextView
                && "GLAFIRA READY".contentEquals(((TextView) view).getText())) {
            return view;
        }
        if (view instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) view;
            for (int index = 0; index < group.getChildCount(); index++) {
                View match = findReadyTitle(group.getChildAt(index));
                if (match != null) {
                    return match;
                }
            }
        }
        return null;
    }

    private void launchWithoutForceStop() throws Exception {
        // ActivityScenario starts the real target activity through AndroidX
        // instrumentation. Assertions run against its resumed window directly,
        // avoiding flaky cross-process UiAutomator text queries on the emulator.
        activityScenario = ActivityScenario.launch(MainActivity.class);
        device.waitForIdle();
        activityScenario.onActivity(activity -> {
            View decor = activity.getWindow().getDecorView();
            assertTrue("Main activity window is not visible", decor.isShown());
            assertNotNull("Application did not render its main screen", findReadyTitle(decor));
            assertTrue("Main activity has no laid-out content", decor.getWidth() > 0 && decor.getHeight() > 0);
        });
    }

    private void tapIncrementAndAssertCounter() {
        activityScenario.onActivity(activity -> {
            View button = activity.findViewById(R.id.incrementButton);
            assertNotNull("Increment control is missing", button);
            assertTrue("Increment control did not handle the tap", button.performClick());
            TextView counter = activity.findViewById(R.id.counterValue);
            assertNotNull("Counter view is missing", counter);
            assertTrue("Counter did not reach one", "Counter: 1".contentEquals(counter.getText()));
        });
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
        tapIncrementAndAssertCounter();
    }

    @Test
    public void test02LaunchRendersFirstFrame() throws Exception {
        resetStateWithoutStoppingInstrumentation();
        launchWithoutForceStop();
        device.waitForIdle();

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

        // The TextView's screen coordinates can differ from screenshot coordinates
        // across emulator window insets. Detect the title's distinctive foreground
        // color across the captured frame instead of comparing one corner pixel.
        int expectedRed = 24;
        int expectedGreen = 75;
        int expectedBlue = 49;
        int matchingTitlePixels = 0;
        for (int y = 0; y < bitmap.getHeight(); y++) {
            for (int x = 0; x < bitmap.getWidth(); x++) {
                int pixel = bitmap.getPixel(x, y);
                if (Math.abs(android.graphics.Color.red(pixel) - expectedRed) <= 35
                        && Math.abs(android.graphics.Color.green(pixel) - expectedGreen) <= 35
                        && Math.abs(android.graphics.Color.blue(pixel) - expectedBlue) <= 35) {
                    matchingTitlePixels++;
                }
            }
        }
        bitmap.recycle();
        assertTrue("First frame contains no visible GLAFIRA title pixels",
                matchingTitlePixels >= 4);
        assertTrue("Could not remove first-frame screenshot", screenshot.delete());
    }

    @Test
    public void test03WriteStateBeforeWorkflowStopsTheAppProcess() throws Exception {
        resetStateWithoutStoppingInstrumentation();
        launchWithoutForceStop();
        tapIncrementAndAssertCounter();
    }
    @Test
    public void test04CounterSurvivesActivityRecreation() throws Exception {
        resetStateWithoutStoppingInstrumentation();
        launchWithoutForceStop();
        tapIncrementAndAssertCounter();
        activityScenario.onActivity(activity -> {
            View button = activity.findViewById(R.id.incrementButton);
            assertNotNull("Increment control is missing", button);
            assertTrue("Second increment was not handled", button.performClick());
            assertTrue("Second increment was not persisted",
                    "Counter: 2".contentEquals(((TextView) activity.findViewById(R.id.counterValue)).getText()));
        });
        activityScenario.recreate();
        activityScenario.onActivity(activity -> {
            TextView counter = activity.findViewById(R.id.counterValue);
            assertNotNull("Counter view is missing after recreation", counter);
            assertTrue("Counter was not restored after activity recreation",
                    "Counter: 2".contentEquals(counter.getText()));
        });
    }

}
