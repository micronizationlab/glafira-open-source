package com.glafira.mobile.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.glafira.mobile.projects.DeviceSessionAction
import com.glafira.mobile.ui.components.GlafiraFlowerLogo
import com.glafira.mobile.ui.components.StatusFlower

private data class AppDestination(val route: String, val label: String)

private val destinations = listOf(
    AppDestination("notes", "Notes"),
    AppDestination("pairing", "Connect"),
    AppDestination("shared", "Shared"),
)

@Composable
fun GlafiraApp(
    viewModel: GlafiraViewModel,
    onScanPairingQr: () -> Unit,
    onConfirmPairing: () -> Unit,
    onCancelPairing: () -> Unit,
    onConfirmDisconnect: () -> Unit,
    onCancelDisconnect: () -> Unit,
    onRefreshShared: () -> Unit,
    onSessionAction: (DeviceSessionAction) -> Unit,
    onProjectClick: (String) -> Unit,
    onTaskClick: (String) -> Unit,
    onSaveNote: (Long?, String, String) -> Boolean,
    onConfirmDelete: () -> Unit,
    onCancelDelete: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    MaterialTheme {
    val navController = rememberNavController()
    val backStack by navController.currentBackStackEntryAsState()
    val currentRoute = backStack?.destination?.route ?: "notes"
    val showNavigation = currentRoute != "note-editor"

    Scaffold(
        bottomBar = {
            if (showNavigation) {
                NavigationBar {
                    destinations.forEach { destination ->
                        NavigationBarItem(
                            selected = currentRoute == destination.route,
                            onClick = {
                                navController.navigate(destination.route) {
                                    popUpTo(navController.graph.findStartDestination().id) {
                                        saveState = true
                                    }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = { Text(destination.label.take(1)) },
                            label = { Text(destination.label) },
                        )
                    }
                }
            }
        },
    ) { padding ->
        Surface(
            modifier = Modifier.fillMaxSize().padding(padding),
            color = MaterialTheme.colorScheme.background,
        ) {
            NavHost(navController = navController, startDestination = "notes") {
                composable("notes") {
                    NotesScreen(
                        state = state,
                        onCreate = {
                            viewModel.openEditor(null)
                            navController.navigate("note-editor")
                        },
                        onEdit = { note ->
                            viewModel.openEditor(note)
                            navController.navigate("note-editor")
                        },
                    )
                }
                composable("pairing") {
                    PairingScreen(
                        state = state,
                        onDeviceNameChange = { name ->
                            viewModel.update { it.copy(pairingDeviceName = name.take(80)) }
                        },
                        onScan = onScanPairingQr,
                        onDisconnect = { viewModel.update { it.copy(showDisconnectConfirmation = true) } },
                    )
                }
                composable("shared") {
                    SharedScreen(
                        state = state,
                        onRefresh = onRefreshShared,
                        onSessionAction = onSessionAction,
                        onProject = { project -> onProjectClick(project.id) },
                        onTask = { task -> onTaskClick(task.id) },
                    )
                }
                composable("note-editor") {
                    NoteEditorScreen(
                        state = state,
                        onTitleChange = { title -> viewModel.update { it.copy(editingTitle = title) } },
                        onBodyChange = { body -> viewModel.update { it.copy(editingBody = body) } },
                        onSave = {
                            if (onSaveNote(state.editingNoteId, state.editingTitle, state.editingBody)) {
                                navController.popBackStack()
                            }
                        },
                        onCancel = {
                            viewModel.closeEditor()
                            navController.popBackStack()
                        },
                        onDelete = {
                            viewModel.update { it.copy(showDeleteConfirmation = true) }
                        },
                    )
                }
            }
        }
    }

    if (state.showPairingConfirmation) {
        AlertDialog(
            onDismissRequest = onCancelPairing,
            title = { Text("Connect to GLAFIRA Windows Mother?") },
            text = { Text(state.pairingConfirmationMessage) },
            confirmButton = { Button(onClick = onConfirmPairing) { Text("Connect") } },
            dismissButton = { TextButton(onClick = onCancelPairing) { Text("Cancel") } },
        )
    }
    if (state.showDisconnectConfirmation) {
        AlertDialog(
            onDismissRequest = onCancelDisconnect,
            title = { Text("Disconnect this device?") },
            text = {
                Text(
                    "This removes the local Bridge pairing, owner context and Android Keystore identity. " +
                        "Private notes remain on this device. This does not revoke the trusted-device record " +
                        "in Windows Mother and is not a remote wipe."
                )
            },
            confirmButton = {
                Button(onClick = onConfirmDisconnect, enabled = !state.disconnectInProgress) {
                    Text("Disconnect")
                }
            },
            dismissButton = { TextButton(onClick = onCancelDisconnect) { Text("Cancel") } },
        )
    }
    if (state.showDeleteConfirmation && state.editingNoteId != null) {
        AlertDialog(
            onDismissRequest = onCancelDelete,
            title = { Text("Delete note?") },
            text = { Text("This note will be removed from this device.") },
            confirmButton = { Button(onClick = { onConfirmDelete(); navController.popBackStack() }) { Text("Delete") } },
            dismissButton = { TextButton(onClick = onCancelDelete) { Text("Cancel") } },
        )
    }
    state.detailTitle?.let { title ->
        AlertDialog(
            onDismissRequest = viewModel::closeDetail,
            title = { Text(title) },
            text = { Text(state.detailBody) },
            confirmButton = { TextButton(onClick = viewModel::closeDetail) { Text("Close") } },
        )
    }
    }
}

@Composable
private fun NotesScreen(
    state: GlafiraUiState,
    onCreate: () -> Unit,
    onEdit: (com.glafira.mobile.PrivateNote) -> Unit,
) {
    Column(Modifier.fillMaxSize().padding(20.dp)) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            GlafiraFlowerLogo()
            Text("GLAFIRA READY", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        }
        Text("Private notes · stored only on this device", style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.height(16.dp))
        Button(onClick = onCreate, modifier = Modifier.fillMaxWidth()) { Text("New note") }
        Spacer(Modifier.height(12.dp))
        if (state.notes.isEmpty()) {
            Text("No private notes yet", modifier = Modifier.padding(vertical = 24.dp))
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(state.notes, key = { it.id }) { note ->
                    Card(Modifier.fillMaxWidth().clickable { onEdit(note) }) {
                        Column(Modifier.padding(16.dp)) {
                            Text(note.title, style = MaterialTheme.typography.titleMedium)
                            if (note.body.isNotBlank()) {
                                Text(note.body.take(180), style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NoteEditorScreen(
    state: GlafiraUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    onCancel: () -> Unit,
    onDelete: () -> Unit,
) {
    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(if (state.editingNoteId == null) "New private note" else "Edit private note",
            style = MaterialTheme.typography.headlineSmall)
        OutlinedTextField(
            value = state.editingTitle,
            onValueChange = onTitleChange,
            label = { Text("Title") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        OutlinedTextField(
            value = state.editingBody,
            onValueChange = onBodyChange,
            label = { Text("Note") },
            modifier = Modifier.fillMaxWidth().weight(1f),
            minLines = 5,
        )
        Button(onClick = onSave, modifier = Modifier.fillMaxWidth()) { Text("Save note") }
        OutlinedButton(onClick = onCancel, modifier = Modifier.fillMaxWidth()) { Text("Cancel") }
        if (state.editingNoteId != null) {
            TextButton(onClick = onDelete, modifier = Modifier.fillMaxWidth()) { Text("Delete note") }
        }
    }
}

@Composable
private fun PairingScreen(
    state: GlafiraUiState,
    onDeviceNameChange: (String) -> Unit,
    onScan: () -> Unit,
    onDisconnect: () -> Unit,
) {
    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Connect to Windows Mother", style = MaterialTheme.typography.headlineSmall)
        OutlinedTextField(
            value = state.pairingDeviceName,
            onValueChange = onDeviceNameChange,
            label = { Text("Device name") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )
        Button(onClick = onScan, enabled = !state.pairingInProgress, modifier = Modifier.fillMaxWidth()) {
            if (state.pairingInProgress) CircularProgressIndicator()
            else Text("Scan pairing QR")
        }
        Text(state.pairingStatus, style = MaterialTheme.typography.bodyMedium)
        OutlinedButton(
            onClick = onDisconnect,
            enabled = !state.pairingInProgress && !state.disconnectInProgress,
            modifier = Modifier.fillMaxWidth(),
        ) { Text("Disconnect / forget this device") }
    }
}

@Composable
private fun SharedScreen(
    state: GlafiraUiState,
    onRefresh: () -> Unit,
    onSessionAction: (DeviceSessionAction) -> Unit,
    onProject: (com.glafira.mobile.projects.SharedProject) -> Unit,
    onTask: (com.glafira.mobile.projects.SharedTask) -> Unit,
) {
    val snapshot = state.sharedSnapshot
    Column(Modifier.fillMaxSize().padding(20.dp)) {
        Text("Shared projects and tasks", style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(8.dp))
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            StatusFlower(
                isCurrent = snapshot.freshness == com.glafira.mobile.projects.SharedReadFreshness.CURRENT,
            )
            Text(state.sharedReadStatus, style = MaterialTheme.typography.bodyMedium)
        }
        state.sessionPresentation?.let { presentation ->
            Spacer(Modifier.height(12.dp))
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(presentation.title, fontWeight = FontWeight.SemiBold)
                    Text(presentation.detail, style = MaterialTheme.typography.bodyMedium)
                    if (presentation.action != DeviceSessionAction.NONE) {
                        OutlinedButton(
                            onClick = { onSessionAction(presentation.action) },
                            modifier = Modifier.fillMaxWidth(),
                        ) { Text(presentation.actionLabel) }
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        Button(onClick = onRefresh, modifier = Modifier.fillMaxWidth()) { Text("Refresh from Core Lite") }
        LazyColumn(
            modifier = Modifier.weight(1f),
            contentPadding = PaddingValues(vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (snapshot.projects.isNotEmpty()) {
                item { Text("Projects", style = MaterialTheme.typography.titleMedium) }
                items(snapshot.projects, key = { "project:${it.id}" }) { project ->
                    Card(Modifier.fillMaxWidth().clickable { onProject(project) }) {
                        Text(project.name + if (snapshot.freshness != com.glafira.mobile.projects.SharedReadFreshness.CURRENT) " · stale" else "",
                            Modifier.padding(16.dp))
                    }
                }
            }
            if (snapshot.tasks.isNotEmpty()) {
                item { Text("Tasks", style = MaterialTheme.typography.titleMedium) }
                items(snapshot.tasks, key = { "task:${it.id}" }) { task ->
                    Card(Modifier.fillMaxWidth().clickable { onTask(task) }) {
                        Text(task.title + if (snapshot.freshness != com.glafira.mobile.projects.SharedReadFreshness.CURRENT) " · stale" else "",
                            Modifier.padding(16.dp))
                    }
                }
            }
            if (snapshot.projects.isEmpty() && snapshot.tasks.isEmpty()) {
                item { Text("No shared projects or tasks are currently available") }
            }
        }
    }
}
