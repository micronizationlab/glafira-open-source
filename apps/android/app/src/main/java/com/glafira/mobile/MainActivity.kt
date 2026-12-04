package com.glafira.mobile

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private val preferences by lazy { getSharedPreferences("glafira_state", MODE_PRIVATE) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.rgb(245, 248, 246))
            contentDescription = "GLAFIRA application root"
        }

        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(32, 32, 32, 32)
        }

        val title = TextView(this).apply {
            text = "GLAFIRA READY"
            textSize = 24f
            setTextColor(Color.rgb(24, 75, 49))
            gravity = Gravity.CENTER
            contentDescription = "GLAFIRA READY"
        }

        val counter = TextView(this).apply {
            id = R.id.counterValue
            textSize = 18f
            gravity = Gravity.CENTER
            setPadding(0, 24, 0, 24)
            setTextColor(Color.DKGRAY)
        }

        var displayedCounter = preferences.getInt("counter", 0)
        fun renderCounter() {
            counter.text = "Counter: " + displayedCounter
        }
        renderCounter()

        val increment = Button(this).apply {
            id = R.id.incrementButton
            text = "Increment"
            setOnClickListener {
                val previousCounter = displayedCounter
                val nextCounter = previousCounter + 1
                val saved = preferences.edit().putInt("counter", nextCounter).commit()
                if (!saved) {
                    // SharedPreferences updates its in-memory map before disk I/O.
                    // Restore the last confirmed value so retries and recreation
                    // cannot expose a value that commit() did not persist.
                    preferences.edit().putInt("counter", previousCounter).apply()
                    displayedCounter = previousCounter
                    renderCounter()
                    Toast.makeText(this@MainActivity, "Unable to save counter", Toast.LENGTH_SHORT).show()
                    return@setOnClickListener
                }
                displayedCounter = nextCounter
                renderCounter()
            }
        }

        content.addView(title, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
        ))
        content.addView(counter, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
        ))
        content.addView(increment, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT
        ))
        root.addView(content, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT
        ))
        setContentView(root)
    }
}
