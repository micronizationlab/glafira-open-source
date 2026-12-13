package com.glafira.mobile.bridge

import android.content.Context

/**
 * Holds only the opaque owner scope returned by a proof-bound, owner-approved
 * device session. A QR claim or pairing record must never populate this store.
 */
class OwnerContextStore(context: Context) {
    private val contextRef = context.applicationContext
    private val preferences = contextRef.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)

    fun currentOwnerScopeId(): String? =
        preferences.getString(OWNER_SCOPE_ID, null)?.takeIf(::isValidOwnerScopeId)

    /** Persist only a scope from an authenticated session; never silently rebind it. */
    fun saveAfterAuthenticatedSession(ownerScopeId: String) {
        require(isValidOwnerScopeId(ownerScopeId)) { "Authenticated owner scope is invalid" }
        val existing = preferences.getString(OWNER_SCOPE_ID, null)
        check(existing == null || existing == ownerScopeId) {
            "Authenticated owner scope changed; disconnect and re-pair this device"
        }
        check(preferences.edit().putString(OWNER_SCOPE_ID, ownerScopeId).commit()) {
            "Unable to persist authenticated owner scope"
        }
    }

    /**
     * Bind session persistence to the exact pairing used to issue the session.
     * Pairing replacement uses the same scheduler monitor for its clear-and-save
     * transaction, so an old response cannot repopulate a replacement pairing.
     */
    fun saveAfterAuthenticatedSession(
        ownerScopeId: String,
        expectedConnection: BridgeConnection,
    ) = com.glafira.mobile.sync.OutboxSyncScheduler.withPairingMutation {
        require(isValidOwnerScopeId(ownerScopeId)) { "Authenticated owner scope is invalid" }
        check(BridgeConnectionStore(contextRef).load() == expectedConnection) {
            "Bridge pairing changed before authenticated owner scope persistence"
        }
        saveAfterAuthenticatedSession(ownerScopeId)
    }

    fun clear() {
        com.glafira.mobile.sync.OutboxSyncScheduler.cancelBeforeMetadataClear(contextRef) {
            check(preferences.edit().clear().commit()) { "Unable to clear owner context" }
            com.glafira.mobile.sync.OutboxSyncScheduler.clearWriteGrantDenial(contextRef)
        }
    }

    /** A late response from an old runtime must not clear a replacement pairing's owner scope. */
    fun clearIfCurrent(ownerScopeId: String, expectedConnection: BridgeConnection): Boolean =
        com.glafira.mobile.sync.OutboxSyncScheduler.cancelBeforeMetadataClearIf(
            contextRef,
            shouldClear = {
                currentOwnerScopeId() == ownerScopeId &&
                    try { BridgeConnectionStore(contextRef).load() == expectedConnection }
                    catch (_: Exception) { false }
            },
            clearMetadata = {
                check(preferences.edit().clear().commit()) { "Unable to clear owner context" }
                com.glafira.mobile.sync.OutboxSyncScheduler.clearWriteGrantDenial(contextRef)
            },
        )

    companion object {
        private const val PREFERENCES = "glafira_owner_context"
        private const val OWNER_SCOPE_ID = "authenticated_owner_scope_id"
        private val OWNER_SCOPE_ID_PATTERN = Regex("^owner_[A-Za-z0-9_-]{32}$")
        private fun isValidOwnerScopeId(value: String): Boolean = OWNER_SCOPE_ID_PATTERN.matches(value)
    }
}
