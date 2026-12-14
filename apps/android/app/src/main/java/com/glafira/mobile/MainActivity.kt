package com.glafira.mobile

import androidx.activity.ComponentActivity
import androidx.activity.result.ActivityResultLauncher
import androidx.activity.compose.setContent
import androidx.lifecycle.ViewModelProvider
import com.glafira.mobile.ui.GlafiraApp
import com.glafira.mobile.ui.GlafiraViewModel
import android.os.Bundle
import android.os.Build
import com.glafira.mobile.bridge.BridgePairingClient
import com.glafira.mobile.bridge.BridgeConnection
import com.glafira.mobile.bridge.BridgeConnectionStore
import com.glafira.mobile.bridge.BridgeHttpException
import com.glafira.mobile.bridge.BridgeSessionClient
import com.glafira.mobile.bridge.DeviceIdentityStore
import com.glafira.mobile.bridge.PairingQrPayload
import com.glafira.mobile.bridge.PairingScanResult
import com.glafira.mobile.bridge.classifyPairingScanResult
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
    private lateinit var pairingScanLauncher: ActivityResultLauncher<ScanOptions>
    private lateinit var notesStore: PrivateNotesStore
    private lateinit var bridgeConnectionStore: BridgeConnectionStore
    private lateinit var uiModel: GlafiraViewModel
    private var sharedReadClient: SharedReadClient? = null
    private var sharedReadStore: OutboxStore? = null
    @Volatile private var sharedReadInProgress = false
    @Volatile private var closeSharedReadStoreWhenIdle = false
    private val sharedReadGeneration = SharedReadRequestGate()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pairingScanLauncher = registerForActivityResult(ScanContract()) { result ->
            handlePairingScanResult(result.contents)
        }
        notesStore = PrivateNotesStore(this)
        bridgeConnectionStore = BridgeConnectionStore(this)
        uiModel = ViewModelProvider(this)[GlafiraViewModel::class.java]
        uiModel.update { if (it.pairingDeviceName.isBlank()) it.copy(pairingDeviceName = Build.MODEL.take(80)) else it }
        refreshNotes()
        setContent {
            GlafiraApp(
                viewModel = uiModel,
                onScanPairingQr = ::startPairingScan,
                onConfirmPairing = {
                    val payload = uiModel.consumePendingPairingPayload()
                    uiModel.update { it.copy(showPairingConfirmation = false) }
                    if (payload != null) submitPairingClaim(payload)
                },
                onCancelPairing = {
                    uiModel.setPendingPairingPayload(null)
                    uiModel.update { it.copy(showPairingConfirmation = false) }
                },
                onConfirmDisconnect = {
                    uiModel.update { it.copy(showDisconnectConfirmation = false) }
                    disconnectLocally()
                },
                onCancelDisconnect = {
                    uiModel.update { it.copy(showDisconnectConfirmation = false) }
                },
                onRefreshShared = { refreshSharedData(forceSessionRenewal = true) },
                onProjectClick = ::showProjectDetail,
                onTaskClick = ::showTaskDetail,
                onSessionAction = { action ->
                    when (action) {
                        DeviceSessionAction.SCAN_PAIRING_QR -> startPairingScan()
                        DeviceSessionAction.REFRESH -> refreshSharedData(forceSessionRenewal = true)
                        DeviceSessionAction.REENROLL -> confirmLocalDisconnect()
                        DeviceSessionAction.NONE -> Unit
                    }
                },
                onSaveNote = ::saveNote,
                onConfirmDelete = {
                    uiModel.state.value.editingNoteId?.let(::deleteNote)
                    uiModel.update { it.copy(showDeleteConfirmation = false) }
                },
                onCancelDelete = { uiModel.update { it.copy(showDeleteConfirmation = false) } },
            )
        }
        refreshSharedData()
    }

    override fun onResume() {
        super.onResume()
        if (uiModel.state.value.disconnectInProgress) return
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

    private fun refreshNotes() {
        uiModel.update { it.copy(notes = notesStore.listNotes()) }
    }

    private fun startPairingScan() {
        val options = ScanOptions()
            .setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            .setPrompt("Scan the QR code shown by GLAFIRA Windows Mother")
            .setBeepEnabled(false)
            .setOrientationLocked(false)
        pairingScanLauncher.launch(options)
    }

    private fun handlePairingScanResult(contents: String?) {
        when (val result = classifyPairingScanResult(contents)) {
            PairingScanResult.Cancelled -> uiModel.update {
                it.copy(pairingStatus = "QR scanning was cancelled or camera permission was not granted")
            }
            is PairingScanResult.Invalid -> uiModel.update { it.copy(pairingStatus = result.message) }
            is PairingScanResult.AwaitingOwnerConfirmation -> {
                val payload = result.payload
                uiModel.setPendingPairingPayload(payload)
                uiModel.update {
                    it.copy(
                        showPairingConfirmation = true,
                        pairingConfirmationMessage =
                            "A one-time pairing request will be sent to " + payload.bridgeUrl + ". " +
                                "The device will remain pending until the owner approves it. " +
                                "The QR code expires at " + payload.expiresAt + ".",
                    )
                }
            }
        }
    }

    private fun submitPairingClaim(payload: PairingQrPayload) {
        if (uiModel.state.value.pairingInProgress || uiModel.state.value.disconnectInProgress) return
        val name = uiModel.state.value.pairingDeviceName
        sharedReadGeneration.invalidate()
        sharedReadInProgress = false
        sharedReadClient = null
        uiModel.update {
            it.copy(
                pairingInProgress = true,
                sharedReadStatus = "Switching Bridge pairing; previous shared data is no longer current",
                sharedSnapshot = SharedReadSnapshot(),
                pairingStatus = "Connecting securely…",
            )
        }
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
                    uiModel.update {
                        it.copy(
                            pairingInProgress = false,
                            pairingStatus = "Pending owner approval. Device ID: " + claim.deviceId,
                        )
                    }
                    if (!isFinishing && !isDestroyed) {
                        sharedReadClient = null
                        refreshSharedData(forceSessionRenewal = true)
                    }
                }
            } catch (error: Exception) {
                runOnUiThread {
                    uiModel.update {
                        it.copy(pairingInProgress = false, pairingStatus = error.message ?: "Pairing failed")
                    }
                    if (!isFinishing && !isDestroyed) refreshSharedData()
                }
            }
        }, "glafira-bridge-pairing").apply {
            isDaemon = true
            start()
        }
    }

    private fun confirmLocalDisconnect() {
        if (uiModel.state.value.pairingInProgress || uiModel.state.value.disconnectInProgress) return
        uiModel.update { it.copy(showDisconnectConfirmation = true) }
    }

    private fun disconnectLocally() {
        if (uiModel.state.value.pairingInProgress || uiModel.state.value.disconnectInProgress) return
        sharedReadGeneration.invalidate()
        sharedReadInProgress = false
        sharedReadClient = null
        uiModel.update {
            it.copy(
                disconnectInProgress = true,
                sharedReadStatus = "Disconnecting local Bridge pairing…",
                sharedSnapshot = SharedReadSnapshot(),
                pairingStatus = "Stopping local Bridge access…",
            )
        }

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
                when (result) {
                    is LocalDisconnectResult.Completed -> uiModel.update {
                        it.copy(
                            disconnectInProgress = false,
                            pairingStatus = "Disconnected locally. Remote Windows trust remains until the owner revokes it.",
                            sharedReadStatus = "NOT PAIRED · Scan a new QR code to connect again.",
                            sessionPresentation = null,
                        )
                    }
                    is LocalDisconnectResult.PartialFailure -> uiModel.update {
                        it.copy(
                            disconnectInProgress = false,
                            pairingStatus = "Local disconnect incomplete at: ${result.failedStep}. Completed: ${result.completedSteps.joinToString()}. Retry to finish. ${result.reason}",
                            sharedReadStatus = "LOCAL DISCONNECT INCOMPLETE · Do not treat this device as fully reset.",
                        )
                    }
                }
            }
        }, "glafira-local-disconnect").apply {
            isDaemon = true
            start()
        }
    }

    private fun refreshSharedData(forceSessionRenewal: Boolean = false) {
        if (uiModel.state.value.pairingInProgress || uiModel.state.value.disconnectInProgress || sharedReadInProgress) return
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
            uiModel.update { it.copy(sharedReadStatus = error.message ?: "Saved Bridge connection is invalid; scan the QR again") }
            return
        }
        if (client == null) {
            uiModel.update { it.copy(sharedReadStatus = "Pair this device with Windows Mother to load shared data") }
            return
        }
        val requestPairing = try { bridgeConnectionStore.load() } catch (_: Exception) { null }
        sharedReadInProgress = true
        uiModel.update { it.copy(sharedReadStatus = "Connecting securely to Core Lite…") }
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
        val status = when (snapshot.freshness) {
            SharedReadFreshness.CURRENT -> "CURRENT · " + snapshot.message
            SharedReadFreshness.STALE -> "STALE · " + snapshot.message
            SharedReadFreshness.OFFLINE -> "OFFLINE · " + snapshot.message
            SharedReadFreshness.ACCESS_DENIED -> "ACCESS NOT GRANTED · " + snapshot.message
            SharedReadFreshness.SESSION_EXPIRED -> "DEVICE NOT TRUSTED · " + snapshot.message
            SharedReadFreshness.NOT_PAIRED -> "NOT PAIRED · " + snapshot.message
            SharedReadFreshness.ERROR -> "ERROR · " + snapshot.message
        }
        val ownerScopeId = OwnerContextStore(this).currentOwnerScopeId()
        val pairing = try { bridgeConnectionStore.load() } catch (_: Exception) { null }
        val writeGrantDenied = ownerScopeId != null && pairing != null &&
            OutboxSyncScheduler.isWriteGrantDenied(this, ownerScopeId, pairing.deviceId)
        val presentation = DeviceSessionPresenter.present(
            snapshot = snapshot,
            paired = pairing != null,
            writeGrantDenied = writeGrantDenied,
        )
        uiModel.update {
            it.copy(
                sharedReadStatus = status,
                sharedSnapshot = snapshot,
                sessionPresentation = presentation,
            )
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
                        uiModel.showDetail(
                            project.name,
                            (project.description ?: "No description") + "\n\nCore version: " + project.version,
                        )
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
                        uiModel.showDetail(task.title, details)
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
                uiModel.showDetail("Unable to verify shared item", message)
            }
        }
    }

    private fun saveNote(noteId: Long?, title: String, body: String): Boolean {
        try {
            if (noteId == null) notesStore.createNote(title, body)
            else notesStore.updateNote(noteId, title, body)
            refreshNotes()
            uiModel.closeEditor()
            return true
        } catch (error: IllegalArgumentException) {
            uiModel.showDetail("Invalid note", error.message ?: "Invalid note")
            return false
        } catch (error: IllegalStateException) {
            uiModel.showDetail("Unable to save note", error.message ?: "Unable to save note")
            return false
        }
    }

    private fun deleteNote(noteId: Long) {
        notesStore.deleteNote(noteId)
        refreshNotes()
        uiModel.closeEditor()
    }

}
