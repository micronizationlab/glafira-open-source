package com.glafira.mobile

import android.app.Activity
import android.app.AlertDialog
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {
    private lateinit var notesStore: PrivateNotesStore
    private lateinit var content: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        notesStore = PrivateNotesStore(this)
        renderList()
    }

    override fun onDestroy() {
        if (::notesStore.isInitialized) notesStore.close()
        super.onDestroy()
    }

    private fun renderList() {
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 24, 24, 24)
            setBackgroundColor(Color.rgb(245, 248, 246))
        }
        content.addView(TextView(this).apply {
            text = "GLAFIRA READY"; textSize = 24f; setTextColor(Color.rgb(24, 75, 49))
            gravity = Gravity.CENTER; contentDescription = "GLAFIRA READY"
        }, matchWrap())
        content.addView(TextView(this).apply {
            text = "Private notes"; textSize = 20f; setTextColor(Color.DKGRAY); setPadding(0, 24, 0, 12)
        }, matchWrap())
        content.addView(Button(this).apply {
            id = R.id.newNoteButton; text = "New note"; setOnClickListener { renderEditor(null, "", "") }
        }, matchWrap())

        val notes = notesStore.listNotes()
        if (notes.isEmpty()) {
            content.addView(TextView(this).apply {
                id = R.id.notesEmptyState; text = "No private notes yet"; textSize = 16f
                setTextColor(Color.DKGRAY); gravity = Gravity.CENTER; setPadding(0, 32, 0, 0)
            }, matchWrap())
        } else {
            notes.forEach { note ->
                content.addView(Button(this).apply {
                    id = R.id.noteItem
                    text = if (note.body.isBlank()) note.title else note.title + "\n" + note.body.take(100)
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    contentDescription = "Private note: " + note.title
                    setOnClickListener { renderEditor(note, note.title, note.body) }
                }, matchWrap())
            }
        }
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun renderEditor(note: PrivateNote?, initialTitle: String, initialBody: String) {
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(24, 24, 24, 24)
            setBackgroundColor(Color.rgb(245, 248, 246))
        }
        content.addView(TextView(this).apply {
            text = if (note == null) "New private note" else "Edit private note"
            textSize = 22f; setTextColor(Color.rgb(24, 75, 49))
        }, matchWrap())
        val titleInput = EditText(this).apply {
            id = R.id.noteTitleInput; hint = "Title"; setSingleLine(true); setText(initialTitle)
        }
        val bodyInput = EditText(this).apply {
            id = R.id.noteBodyInput; hint = "Note"; minLines = 5
            gravity = Gravity.TOP or Gravity.START; setText(initialBody)
        }
        content.addView(titleInput, matchWrap())
        content.addView(bodyInput, matchWrap())
        content.addView(Button(this).apply {
            id = R.id.saveNoteButton; text = "Save note"
            setOnClickListener {
                try {
                    if (note == null) notesStore.createNote(titleInput.text.toString(), bodyInput.text.toString())
                    else notesStore.updateNote(note.id, titleInput.text.toString(), bodyInput.text.toString())
                    renderList()
                } catch (error: IllegalArgumentException) {
                    Toast.makeText(this@MainActivity, error.message ?: "Invalid note", Toast.LENGTH_SHORT).show()
                } catch (error: IllegalStateException) {
                    Toast.makeText(this@MainActivity, error.message ?: "Unable to save note", Toast.LENGTH_SHORT).show()
                }
            }
        }, matchWrap())
        content.addView(Button(this).apply {
            id = R.id.cancelNoteButton; text = "Cancel"; setOnClickListener { renderList() }
        }, matchWrap())
        if (note != null) content.addView(Button(this).apply {
            id = R.id.deleteNoteButton; text = "Delete note"
            setOnClickListener {
                AlertDialog.Builder(this@MainActivity).setTitle("Delete note?")
                    .setMessage("This note will be removed from this device.")
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Delete") { _, _ -> notesStore.deleteNote(note.id); renderList() }
                    .show()
            }
        }, matchWrap())
        setContentView(ScrollView(this).apply { addView(content) })
    }

    private fun matchWrap() = LinearLayout.LayoutParams(
        LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
    )
}
