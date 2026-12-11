package com.glafira.mobile.bridge

import android.content.Context

/**
 * Holds only the owner identifier established by the Android owner-authentication
 * boundary. Pairing alone must never populate this store.
 */
class OwnerContextStore(context: Context) {
    private val preferences = context.applicationContext.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)

    fun currentOwnerId(): String? = preferences.getString(OWNER_ID, null)?.takeIf(::isValidOwnerId)

    fun saveAfterOwnerAuthentication(ownerId: String) {
        require(isValidOwnerId(ownerId)) { "Authenticated owner identifier is invalid" }
        check(preferences.edit().putString(OWNER_ID, ownerId).commit()) {
            "Unable to persist authenticated owner context"
        }
        com.glafira.mobile.sync.OutboxSyncScheduler.schedule(contextRef, ownerId)
    }

    fun clear() {
        check(preferences.edit().clear().commit()) { "Unable to clear owner context" }
        // Logout is also a hard stop for future background delivery.
        com.glafira.mobile.sync.OutboxSyncScheduler.cancel(context = preferencesContext)
    }

    private val preferencesContext: Context
        get() = contextRef

    companion object {
        private const val PREFERENCES = "glafira_owner_context"
        private const val OWNER_ID = "authenticated_owner_id"
        private val OWNER_ID_PATTERN = Regex("^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
        private fun isValidOwnerId(value: String): Boolean = OWNER_ID_PATTERN.matches(value)
    }

    private val contextRef = context.applicationContext
}
