package com.glafira.mobile.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.atomic.AtomicReference

@RunWith(AndroidJUnit4::class)
class GlafiraComposeNavigationTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun primaryNavigationOpensPairingAndSharedScreens() {
        val viewModel = GlafiraViewModel()
        var scanRequested = false
        composeRule.setContent {
            MaterialTheme {
                GlafiraApp(
                    viewModel = viewModel,
                    onScanPairingQr = { scanRequested = true },
                    onConfirmPairing = {},
                    onCancelPairing = {},
                    onConfirmDisconnect = {},
                    onCancelDisconnect = {},
                    onRefreshShared = {},
                    onSessionAction = {},
                    onProjectClick = {},
                    onTaskClick = {},
                    onSaveNote = { _, _, _ -> true },
                    onConfirmDelete = {},
                    onCancelDelete = {},
                )
            }
        }

        composeRule.onNodeWithText("No private notes yet").assertIsDisplayed()
        composeRule.onNodeWithContentDescription("GLAFIRA").assertIsDisplayed()
        composeRule.onNodeWithText("Connect").performClick()
        composeRule.onNodeWithText("Connect to Windows Mother").assertIsDisplayed()
        composeRule.onNodeWithText("Scan pairing QR").performClick()
        assert(scanRequested)

        composeRule.onNodeWithText("Shared").performClick()
        composeRule.onNodeWithText("Shared projects and tasks").assertIsDisplayed()
        composeRule.onNodeWithContentDescription("Data may be stale").assertIsDisplayed()
    }

    @Test
    fun noteEditorReturnsToListOnlyAfterSuccessfulSave() {
        val viewModel = GlafiraViewModel()
        val savedTitle = AtomicReference<String?>(null)
        val savedBody = AtomicReference<String?>(null)
        composeRule.setContent {
            MaterialTheme {
                GlafiraApp(
                    viewModel = viewModel,
                    onScanPairingQr = {},
                    onConfirmPairing = {},
                    onCancelPairing = {},
                    onConfirmDisconnect = {},
                    onCancelDisconnect = {},
                    onRefreshShared = {},
                    onSessionAction = {},
                    onProjectClick = {},
                    onTaskClick = {},
                    onSaveNote = { _, title, body ->
                        savedTitle.set(title)
                        savedBody.set(body)
                        true
                    },
                    onConfirmDelete = {},
                    onCancelDelete = {},
                )
            }
        }

        composeRule.onNodeWithText("New note").performClick()
        composeRule.onNodeWithText("New private note").assertIsDisplayed()
        composeRule.onNodeWithText("Title").performTextInput("Local note")
        composeRule.onNodeWithText("Note").performTextInput("Device-only content")
        composeRule.onNodeWithText("Save note").performClick()

        composeRule.runOnIdle {
            assert(savedTitle.get() == "Local note")
            assert(savedBody.get() == "Device-only content")
        }
        composeRule.onNodeWithText("No private notes yet").assertIsDisplayed()
    }
    @Test
    fun deletingANoteRequiresExplicitConfirmation() {
        val viewModel = GlafiraViewModel()
        viewModel.update {
            it.copy(notes = listOf(com.glafira.mobile.PrivateNote(7L, "Protected note", "Local body", 1L, 1L)))
        }
        var deleted = false
        composeRule.setContent {
            MaterialTheme {
                GlafiraApp(
                    viewModel = viewModel,
                    onScanPairingQr = {},
                    onConfirmPairing = {},
                    onCancelPairing = {},
                    onConfirmDisconnect = {},
                    onCancelDisconnect = {},
                    onRefreshShared = {},
                    onSessionAction = {},
                    onProjectClick = {},
                    onTaskClick = {},
                    onSaveNote = { _, _, _ -> true },
                    onConfirmDelete = {
                        deleted = true
                        viewModel.update { it.copy(showDeleteConfirmation = false, notes = emptyList()) }
                        viewModel.closeEditor()
                    },
                    onCancelDelete = { viewModel.update { it.copy(showDeleteConfirmation = false) } },
                )
            }
        }

        composeRule.onNodeWithText("Protected note").performClick()
        composeRule.onNodeWithText("Delete note").performClick()
        composeRule.onNodeWithText("Delete note?").assertIsDisplayed()
        composeRule.onNodeWithText("Delete").performClick()
        composeRule.runOnIdle { assert(deleted) }
        composeRule.onNodeWithText("No private notes yet").assertIsDisplayed()
    }
}
