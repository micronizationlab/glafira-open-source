package com.glafira.mobile

import androidx.activity.ComponentActivity
import android.app.AlertDialog
import android.graphics.Color
import android.os.Bundle
import android.os.Build
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import com.glafira.mobile.bridge.BridgePairingClient
import com.glafira.mobile.bridge.BridgeConnection
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeSessionClient
import com.glafira.mobile.bridge.DeviceIdentityStore
import com.glafira.mobile.bridge.PairingQrPayload
import com.glafira.mobile.bridge.OwnerContextStore
import com.glafira.mobile.sync.OutboxStore
import com.glafira.mobile.sync.OutboxSyncScheduler
import com.glafira.mobile.projects.SharedReadClient
import com.glafira.mobile.projects.SharedReadFreshness
import com.glafira.mobile.projects.SharedReadSnapshot
import com.glafira.mobile.projects.DeviceSessionAction
import com.glafira.mobile.projects.DeviceSessionPresenter
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions

class MainActivity : ComponentActivity() {
    private lateinit var notesStore: PrivateNotesStore
    private lateinit var content: LinearLayout
    private lateinit var pairingDeviceName: EditText
    private lateinit var pairingStatus: TextView
    private var pairingInProgress = false
    private val pairingScanFlow = PairingScanFlow(::submitPairingClaim)
    private val pairingScanLauncher = registerForActivityResult(ScanContract()) { result ->
        when (val outcome = pairingScanFlow.parse(result.contents)) {
            PairingScanOutcome.Cancelled -> {
                pairingStatus.text = "QR scanning was cancelled or camera permission was not granted"
            }
            is PairingScanOutcome.Invalid -> {
                pairingStatus.text = outcome.message
            }
            is PairingScanOutcome.AwaitingOwnerConfirmation -> {
                AlertDialog.Builder(this)
                    .setTitle("Connect to GLAFIRA Windows Mother?")
                    .setMessage(
                        "A one-time pairing request will be sent to " + outcome.payload.bridgeUrl + ". " +
                            "The device will remain pending until the owner approves it. " +
                            "The QR code expires at " + outcome.payload.expiresAt + "."
                    )
                    .setNegativeButton("Cancel") { _, _ -> pairingScanFlow.cancel() }
                    .setPositiveButton("Connect") { _, _ ->
                        when (val confirmation = pairingScanFlow.confirm()) {
                            is PairingScanOutcome.Invalid -> pairingStatus.text = confirmation.message
                            else -> Unit
                        }
                    }
                    .setOnCancelListener { pairingScanFlow.cancel() }
                    .show()
            }
            PairingScanOutcome.ClaimSubmitted,
            PairingScanOutcome.NoPendingConfirmation -> Unit
        }
    }
    private lateinit var bridgeConnectionStore: BridgeConnectionStore
    private lateinit var sharedReadStatus: TextView
    private lateinit var deviceSessionStatus: TextView
    private lateinit var deviceSessionAction: Button
    private lateinit var sharedReadItems: LinearLayout
    private var sharedReadClient: SharedReadClient? = null
    private var sharedReadStore: OutboxStore? = null
    @Volatile private var sharedReadInProgress = false
    @Volatile private var closeSharedReadStoreWhenIdle = false
    private val sharedReadGeneration = SharedReadRequestGate()
    private lateinit var disconnectButton: Button
    @Volatile private var disconnectInProgress = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        notesStore = PrivateNotesStore(this)
        bridgeConnectionStore = BridgeConnectionStore(this)
        renderList()
    }

    override fun onResume() {
        super.onResume()
        if (disconnectInProgress) return
        val ownerId = OwnerContextStore(this).currentOwnerScopeId() ?: return
        Thread({
            try {
                OutboxSyncScheduler.schedule(this, ownerId)
            } catch (_: Exception) {
                // No owner context, pairing, or write grant means no background job.
            }
        }, "glafira-outbox-schedule").apply { isDaemon = true; start() }
    }

    override fun onDestroy() {
        sharedReadGeneration.invalidate()
        closeSharedReadStoreWhenIdle = true
        if (!sharedReadInProgress) {
            sharedReadStore?.close()
            sharedReadStore = null
        }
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
        disconnectButton = Button(this).apply {
            text = "Disconnect / forget this device"
            visibility = View.VISIBLE
            setOnClickListener { confirmLocalDisconnect() }
        }
        content.addView(disconnectButton, matchWrap())
        content.addView(TextView(this).apply {
            text = "Shared projects and tasks"; textSize = 20f
            setTextColor(Color.rgb(24, 75, 49)); setPadding(0, 28, 0, 8)
        }, matchWrap())
        sharedReadStatus = TextView(this).apply {
            textSize = 14f; setTextColor(Color.DKGRAY); setPadding(0, 4, 0, 8)
        }
        content.addView(sharedReadStatus, matchWrap())
        deviceSessionStatus = TextView(this).apply {
            textSize = 14f
            setTextColor(Color.DKGRAY)
            setPadding(0, 4, 0, 8)
            contentDescription = "Device session status"
        }
        content.addView(deviceSessionStatus, matchWrap())
        deviceSessionAction = Button(this).apply {
            visibility = View.GONE
            setOnClickListener {
                when (deviceSessionAction.tag as? DeviceSessionAction) {
                    DeviceSessionAction.SCAN_PAIRING_QR -> startPairingScan()
                    DeviceSessionAction.REFRESH -> refreshSharedData(forceSessionRenewal = true)
                    DeviceSessionAction.REENROLL -> confirmLocalDisconnect()
                    DeviceSessionAction.NONE, null -> Unit
                }
            }
        }
        content.addView(deviceSessionAction, matchWrap())
        content.addView(Button(this).apply {
            text = "Refresh from Core Lite"
            setOnClickListener { refreshSharedData(forceSessionRenewal = true) }
        }, matchWrap())
        sharedReadItems = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        content.addView(sharedReadItems, matchWrap())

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
        refreshSharedData()
    }

    private fun startPairingScan() {
        val options = ScanOptions().apply {
            setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            setPrompt("Scan the QR code shown by GLAFIRA Windows Mother")
            setBeepEnabled(false)
            setOrientationLocked(false)
        }
        pairingScanLauncher.launch(options)
    }

    private fun submitPairingClaim(payload: PairingQrPayload) {
        if (pairingInProgress || disconnectInProgress) return
        val name = pairingDeviceName.text.toString()
        pairingInProgress = true
        sharedReadGeneration.invalidate()
        sharedReadInProgress = false
        sharedReadClient = null
        sharedReadStatus.text = "Switching Bridge pairing; previous shared data is no longer current"
        sharedReadItems.removeAllViews()
        pairingStatus.text = "Connecting securely…"
        Thread({
            try {
                val claim = BridgePairingClient(DeviceIdentityStore(this)).claim(payload, name)
                val replacement = BridgeConnection(payload.bridgeUrl, payload.certificateSha256, claim.deviceId)
                OutboxSyncScheduler.withPairingMutation {
                    val previous = try { bridgeConnectionStore.load() } catch (_: Exception) { null }
                    if (previous != replacement) OwnerContextStore(this).clear()
                    bridgeConnectionStore.save(payload, claim.deviceId)
                }
                runOnUiThread {
                    pairingInProgress = false
                    if (!isFinishing && !isDestroyed) {
                        pairingStatus.text = "Pending owner approval. Device ID: " + claim.deviceId
                        disconnectButton.visibility = View.VISIBLE
                        sharedReadClient = null
                        refreshSharedData(forceSessionRenewal = true)
                    }
                }
            } catch (error: Exception) {
                runOnUiThread {
                    pairingInProgress = false
                    if (!isFinishing && !isDestroyed) {
                        pairingStatus.text = error.message ?: "Pairing failed"
                        refreshSharedData()
                    }
                }
            }
        }, "glafira-bridge-pairing").apply {
            isDaemon = true
            start()
        }
    }


    private fun confirmLocalDisconnect() {
        if (pairingInProgress || disconnectInProgress) return
        AlertDialog.Builder(this)
            .setTitle("Disconnect this device?")
            .setMessage(
                "This removes the local Bridge pairing, owner context and Android Keystore identity. " +
                    "Private notes remain on this device. This does not revoke the trusted-device record " +
                    "in Windows Mother and is not a remote wipe."
            )
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Disconnect") { _, _ -> disconnectLocally() }
            .show()
    }

    private fun disconnectLocally() {
        if (pairingInProgress || disconnectInProgress) return
        disconnectInProgress = true
        sharedReadGeneration.invalidate()
        sharedReadInProgress = false
        sharedReadClient = null
        sharedReadStatus.text = "Disconnecting local Bridge pairing…"
        sharedReadItems.removeAllViews()
        pairingStatus.text = "Stopping local Bridge access…"
        disconnectButton.isEnabled = false

        Thread({
            val result = LocalDisconnectCoordinator(
                clearSharedCache = {
                    val store = sharedReadStore
                    if (store != null) store.clearSharedCacheBinding()
                    else OutboxStore(this).use { it.clearSharedCacheBinding() }
                },
                clearBridgeMetadata = { bridgeConnectionStore.clear() },
                clearOwnerContext = { OwnerContextStore(this).clear() },
                deleteDeviceIdentity = { DeviceIdentityStore(this).deleteForReEnrollment() },
            ).disconnect()
            runOnUiThread {
                disconnectInProgress = false
                if (isFinishing || isDestroyed) return@runOnUiThread
                disconnectButton.isEnabled = true
                when (result) {
                    is LocalDisconnectResult.Completed -> {
                        pairingStatus.text = "Disconnected locally. Remote Windows trust remains until the owner revokes it."
                        sharedReadStatus.text = "NOT PAIRED · Scan a new QR code to connect again."
                        disconnectButton.visibility = View.GONE
                    }
                    is LocalDisconnectResult.PartialFailure -> {
                        pairingStatus.text = "Local disconnect incomplete at: ${result.failedStep}. Completed: ${result.completedSteps.joinToString()}. Retry to finish. ${result.reason}"
                        sharedReadStatus.text = "LOCAL DISCONNECT INCOMPLETE · Do not treat this device as fully reset."
                    }
                }
            }
        }, "glafira-local-disconnect").apply {
            isDaemon = true
            start()
        }
    }

    private fun refreshSharedData(forceSessionRenewal: Boolean = false) {
        if (!::sharedReadStatus.isInitialized || pairingInProgress || disconnectInProgress || sharedReadInProgress) return
        val requestGeneration = sharedReadGeneration.capture()
        val client = try {
            if (sharedReadClient == null) {
                val store = sharedReadStore ?: OutboxStore(this).also { sharedReadStore = it }
                sharedReadClient = SharedReadClient(
                    { bridgeConnectionStore.load() != null },
                    BridgeSessionClient(
                        DeviceIdentityStore(this),
                        bridgeConnectionStore,
                        onAuthenticatedSession = { ownerScopeId, expectedConnection ->
                            OwnerContextStore(this).saveAfterAuthenticatedSession(
                                ownerScopeId,
                                expectedConnection,
                            )
                        },
                    ),
                    syncStore = store,
                )
            }
            sharedReadClient
        } catch (error: Exception) {
            sharedReadStatus.text = error.message ?: "Saved Bridge connection is invalid; scan the QR again"
            return
        }
        if (client == null) {
            sharedReadStatus.text = "Pair this device with Windows Mother to load shared data"
            return
        }
        val requestPairing = try { bridgeConnectionStore.load() } catch (_: Exception) { null }
        sharedReadInProgress = true
        sharedReadStatus.text = "Connecting securely to Core Lite…"
        Thread({
            var completionPosted = false
            try {
                var snapshot = client.refresh(forceSessionRenewal)
                // A stale refresh must never clear or schedule state for a replacement pairing.
                if (sharedReadGeneration.isCurrent(requestGeneration)) {
                    try {
                        val ownerStore = OwnerContextStore(this)
                        if (snapshot.freshness == SharedReadFreshness.SESSION_EXPIRED ||
                            (snapshot.freshness == SharedReadFreshness.OFFLINE &&
                                snapshot.message.contains("pairing changed", ignoreCase = true))
                        ) {
                            val ownerScopeId = ownerStore.currentOwnerScopeId()
                            if (ownerScopeId != null && requestPairing != null) {
                                ownerStore.clearIfCurrent(ownerScopeId, requestPairing)
                            }
                        } else {
                            ownerStore.currentOwnerScopeId()?.let { ownerScopeId ->
                                OutboxSyncScheduler.schedule(this, ownerScopeId, forceRecheck = forceSessionRenewal)
                            }
                        }
                    } catch (_: Exception) {
                        // Preserve the shared-read result; local scheduling/metadata failure is not fatal.
                        snapshot = snapshot.copy(
                            freshness = SharedReadFreshness.ERROR,
                            message = "Unable to update local device-session and sync state",
                        )
                    }
                }
                runOnUiThread {
                    sharedReadInProgress = false
                    if (sharedReadGeneration.isCurrent(requestGeneration) && !isFinishing && !isDestroyed) {
                        renderSharedSnapshot(snapshot)
                    }
                    if (closeSharedReadStoreWhenIdle) {
                        sharedReadStore?.close()
                        sharedReadStore = null
                    }
                }
                completionPosted = true
            } finally {
                if (!completionPosted) {
                    sharedReadInProgress = false
                    if (closeSharedReadStoreWhenIdle) {
                        sharedReadStore?.close()
                        sharedReadStore = null
                    }
                }
            }
        }, "glafira-shared-read").apply {
            isDaemon = true
            start()
        }
    }

    private fun renderSharedSnapshot(snapshot: SharedReadSnapshot) {
        sharedReadStatus.text = when (snapshot.freshness) {
            SharedReadFreshness.CURRENT -> "CURRENT · " + snapshot.message
            SharedReadFreshness.STALE -> "STALE · " + snapshot.message
            SharedReadFreshness.OFFLINE -> "OFFLINE · " + snapshot.message
            SharedReadFreshness.ACCESS_DENIED -> "ACCESS NOT GRANTED · " + snapshot.message
            SharedReadFreshness.SESSION_EXPIRED -> "DEVICE NOT TRUSTED · " + snapshot.message
            SharedReadFreshness.NOT_PAIRED -> "NOT PAIRED · " + snapshot.message
            SharedReadFreshness.ERROR -> "ERROR · " + snapshot.message
        }
        sharedReadStatus.setTextColor(
            if (snapshot.freshness == SharedReadFreshness.CURRENT) Color.rgb(24, 110, 65)
            else Color.rgb(120, 75, 25)
        )
        val ownerScopeId = OwnerContextStore(this).currentOwnerScopeId()
        val pairing = try { bridgeConnectionStore.load() } catch (_: Exception) { null }
        val writeGrantDenied = ownerScopeId != null && pairing != null &&
            OutboxSyncScheduler.isWriteGrantDenied(this, ownerScopeId, pairing.deviceId)
        val presentation = DeviceSessionPresenter.present(
            snapshot = snapshot,
            paired = pairing != null,
            writeGrantDenied = writeGrantDenied,
        )
        deviceSessionStatus.text = presentation.title + "\n" + presentation.detail
        deviceSessionAction.tag = presentation.action
        deviceSessionAction.text = presentation.actionLabel
        deviceSessionAction.visibility =
            if (presentation.action == DeviceSessionAction.NONE) View.GONE else View.VISIBLE
        deviceSessionStatus.setTextColor(
            if (presentation.action == DeviceSessionAction.NONE) Color.rgb(24, 110, 65)
            else Color.rgb(120, 75, 25)
        )
        sharedReadItems.removeAllViews()
        if (snapshot.projects.isNotEmpty()) {
            sharedReadItems.addView(TextView(this).apply {
                text = "Projects"; textSize = 17f; setTextColor(Color.DKGRAY); setPadding(0, 12, 0, 4)
            }, matchWrap())
            snapshot.projects.forEach { project ->
                sharedReadItems.addView(Button(this).apply {
                    text = project.name + if (snapshot.freshness != SharedReadFreshness.CURRENT) " · stale" else ""
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    setOnClickListener { showProjectDetail(project.id) }
                }, matchWrap())
            }
        }
        if (snapshot.tasks.isNotEmpty()) {
            sharedReadItems.addView(TextView(this).apply {
                text = "Tasks"; textSize = 17f; setTextColor(Color.DKGRAY); setPadding(0, 16, 0, 4)
            }, matchWrap())
            snapshot.tasks.forEach { task ->
                sharedReadItems.addView(Button(this).apply {
                    text = task.title + if (snapshot.freshness != SharedReadFreshness.CURRENT) " · stale" else ""
                    gravity = Gravity.START or Gravity.CENTER_VERTICAL
                    setOnClickListener { showTaskDetail(task.id) }
                }, matchWrap())
            }
        }
        if (snapshot.projects.isEmpty() && snapshot.tasks.isEmpty()) {
            sharedReadItems.addView(TextView(this).apply {
                text = "No shared projects or tasks are currently available"
                setTextColor(Color.DKGRAY); setPadding(0, 12, 0, 8)
            }, matchWrap())
        }
    }

    private fun showProjectDetail(projectId: String) {
        val client = sharedReadClient ?: return
        val requestGeneration = sharedReadGeneration.capture()
        Thread({
            try {
                val project = client.projectDetail(projectId)
                runOnUiThread {
                    if (!isFinishing && !isDestroyed &&
                        sharedReadGeneration.isCurrent(requestGeneration) && client === sharedReadClient
                    ) {
                        AlertDialog.Builder(this)
                            .setTitle(project.name)
                            .setMessage((project.description ?: "No description") + "\n\nCore version: " + project.version)
                            .setPositiveButton("Close", null)
                            .show()
                    }
                }
            } catch (error: Exception) {
                showSharedDetailError(client, requestGeneration, error)
            }
        }, "glafira-project-detail").apply { isDaemon = true; start() }
    }

    private fun showTaskDetail(taskId: String) {
        val client = sharedReadClient ?: return
        val requestGeneration = sharedReadGeneration.capture()
        Thread({
            try {
                val task = client.taskDetail(taskId)
                val details = buildString {
                    append(task.description ?: "No description")
                    task.status?.let { append("\nStatus: ").append(it) }
                    task.projectId?.let { append("\nProject: ").append(it) }
                    task.dueAt?.let { append("\nDue: ").append(it) }
                    if (task.labels.isNotEmpty()) append("\nLabels: ").append(task.labels.joinToString(", "))
                    append("\n\nCore version: ").append(task.version)
                }
                runOnUiThread {
                    if (!isFinishing && !isDestroyed &&
                        sharedReadGeneration.isCurrent(requestGeneration) && client === sharedReadClient
                    ) {
                        AlertDialog.Builder(this)
                            .setTitle(task.title)
                            .setMessage(details)
                            .setPositiveButton("Close", null)
                            .show()
                    }
                }
            } catch (error: Exception) {
                showSharedDetailError(client, requestGeneration, error)
            }
        }, "glafira-task-detail").apply { isDaemon = true; start() }
    }

    private fun showSharedDetailError(
        client: SharedReadClient,
        requestGeneration: Long,
        error: Exception,
    ) {
        runOnUiThread {
            if (!isFinishing && !isDestroyed &&
                sharedReadGeneration.isCurrent(requestGeneration) && client === sharedReadClient
            ) {
                renderSharedSnapshot(client.snapshot())
                val message = when (error) {
                    is BridgeHttpException -> error.message ?: "Core Lite read failed"
                    else -> error.message ?: "Unable to read shared item"
                }
                Toast.makeText(this, message, Toast.LENGTH_LONG).show()
            }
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
