package com.glafira.mobile

import android.app.Activity
import android.graphics.Canvas
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView

class MainActivity : Activity() {
    private val preferences by lazy { getSharedPreferences("glafira_state", MODE_PRIVATE) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        preferences.edit().putBoolean("first_frame_rendered", false).apply()

        val root = object : FrameLayout(this) {
            override fun onDraw(canvas: Canvas) {
                super.onDraw(canvas)
                if (!preferences.getBoolean("first_frame_rendered", false)) {
                    preferences.edit().putBoolean("first_frame_rendered", true).commit()
                }
            }
        }.apply {
            setWillNotDraw(false)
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

        fun renderCounter() {
            counter.text = "Counter: " + preferences.getInt("counter", 0)
        }
        renderCounter()

        val increment = Button(this).apply {
            id = R.id.incrementButton
            text = "Increment"
            setOnClickListener {
                preferences.edit()
                    .putInt("counter", preferences.getInt("counter", 0) + 1)
                    .commit()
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