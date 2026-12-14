package com.glafira.mobile.ui

import androidx.lifecycle.ViewModel
import com.glafira.mobile.PrivateNote
import com.glafira.mobile.projects.DeviceSessionPresentation
import com.glafira.mobile.projects.SharedReadSnapshot
import com.glafira.mobile.bridge.PairingQrPayload
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/**
 * Presentation-only state. Durable notes, pairing credentials, sessions and shared
 * records remain in their existing stores/clients; nothing here is SavedStateHandle-backed.
 */
data class GlafiraUiState(
    val notes: List<PrivateNote> = emptyList(),
    val editingNoteId: Long? = null,
    val editingTitle: String = "",
    val editingBody: String = "",
    val pairingDeviceName: String = "",
    val pairingStatus: String = "Not paired",
    val pairingInProgress: Boolean = false,
    val showPairingConfirmation: Boolean = false,
    val pairingConfirmationMessage: String = "",
    val showDisconnectConfirmation: Boolean = false,
    val showDeleteConfirmation: Boolean = false,
    val disconnectInProgress: Boolean = false,
    val sharedReadStatus: String = "Connect this Android device to Windows Mother first",
    val sessionPresentation: DeviceSessionPresentation? = null,
    val sharedSnapshot: SharedReadSnapshot = SharedReadSnapshot(),
    val detailTitle: String? = null,
    val detailBody: String = "",
)

class GlafiraViewModel : ViewModel() {
    // Ephemeral pairing material survives configuration changes but is never saved to disk or UI state.
    private var pendingPairingPayload: PairingQrPayload? = null

    private val mutableState = MutableStateFlow(GlafiraUiState())
    val state: StateFlow<GlafiraUiState> = mutableState.asStateFlow()

    fun update(transform: (GlafiraUiState) -> GlafiraUiState) {
        mutableState.update(transform)
    }

    fun setPendingPairingPayload(payload: PairingQrPayload?) { pendingPairingPayload = payload }

    fun consumePendingPairingPayload(): PairingQrPayload? = pendingPairingPayload.also { pendingPairingPayload = null }

    fun openEditor(note: PrivateNote?) {
        update {
            it.copy(
                editingNoteId = note?.id,
                editingTitle = note?.title.orEmpty(),
                editingBody = note?.body.orEmpty(),
            )
        }
    }

    fun closeEditor() {
        update { it.copy(editingNoteId = null, editingTitle = "", editingBody = "") }
    }

    fun showDetail(title: String, body: String) {
        update { it.copy(detailTitle = title, detailBody = body) }
    }

    fun closeDetail() {
        update { it.copy(detailTitle = null, detailBody = "") }
    }
}
