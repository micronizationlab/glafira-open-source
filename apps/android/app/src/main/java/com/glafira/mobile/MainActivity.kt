package com.glafira.mobile

import android.app.Activity
import android.app.AlertDialog
import android.graphics.Color
import android.os.Bundle
import android.os.Build
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import com.glafira.mobile.bridge.BridgePairingClient
import com.glafira.mobile.bridge.DeviceIdentityStore
import com.glafira.mobile.bridge.DeviceEnrollmentStore
import com.glafira.mobile.bridge.PairingQrPayload
import com.google.zxing.integration.android.IntentIntegrator

class MainActivity : Activity() {
    private lateinit var notesStore: PrivateNotesStore
    private lateinit var content: LinearLayout
    private lateinit var pairingDeviceName: EditText
    private lateinit var pairingStatus: TextView
    private var pairingInProgress = false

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
        content.addView(TextView(this).apply {
            text = "Connect Android to Windows Mother"; textSize = 18f
            setTextColor(Color.rgb(24, 75, 49)); setPadding(0, 28, 0, 8)
        }, matchWrap())
        pairingDeviceName = EditText(this).apply {
            hint = "Device name"; setSingleLine(true); setText(Build.MODEL.take(80))
        }
        content.addView(pairingDeviceName, matchWrap())
        content.addView(Button(this).apply {
            text = "Scan pairing QR"
            setOnClickListener { startPairingScan() }
        }, matchWrap())
        pairingStatus = TextView(this).apply {
            textSize = 14f; setTextColor(Color.DKGRAY); setPadding(0, 8, 0, 12)
        }
        content.addView(pairingStatus, matchWrap())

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

    private fun startPairingScan() {
        IntentIntegrator(this).apply {
            setDesiredBarcodeFormats(IntentIntegrator.QR_CODE)
            setPrompt("Scan the QR code shown by GLAFIRA Windows Mother")
            setBeepEnabled(false)
            setOrientationLocked(false)
            initiateScan()
        }
    }

    @Deprecated("Deprecated in Android API; retained for the scanner Activity result contract")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: android.content.Intent?) {
        val scan = IntentIntegrator.parseActivityResult(requestCode, resultCode, data)
        if (scan != null) {
            val rawPayload = scan.contents
            if (rawPayload == null) {
                pairingStatus.text = "QR scanning was cancelled or camera permission was not granted"
                return
            }
            val payload = try {
                PairingQrPayload.parse(rawPayload)
            } catch (error: IllegalArgumentException) {
                pairingStatus.text = error.message ?: "Invalid pairing QR code"
                return
            }
            AlertDialog.Builder(this)
                .setTitle("Connect to GLAFIRA Windows Mother?")
                .setMessage(
                    "A one-time pairing request will be sent to " + payload.bridgeUrl + ". " +
                        "The device will remain pending until the owner approves it. " +
                        "The QR code expires at " + payload.expiresAt + "."
                )
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Connect") { _, _ -> submitPairingClaim(payload) }
                .show()
            return
        }
        super.onActivityResult(requestCode, resultCode, data)
    }

    private fun submitPairingClaim(payload: PairingQrPayload) {
        if (pairingInProgress) return
        val name = pairingDeviceName.text.toString()
        pairingInProgress = true
        pairingStatus.text = "Connecting securely…"
        Thread({
            try {
                val claim = BridgePairingClient(
                    DeviceIdentityStore(this),
                    enrollmentStore = DeviceEnrollmentStore(this),
                ).claim(payload, name)
                runOnUiThread {
                    pairingInProgress = false
                    if (!isFinishing && !isDestroyed) {
                        pairingStatus.text = "Pending owner approval. Device ID: " + claim.deviceId
                    }
                }
            } catch (error: Exception) {
                runOnUiThread {
                    pairingInProgress = false
                    if (!isFinishing && !isDestroyed) {
                        pairingStatus.text = error.message ?: "Pairing failed"
                    }
                }
            }
        }, "glafira-bridge-pairing").apply {
            isDaemon = true
            start()
        }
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
