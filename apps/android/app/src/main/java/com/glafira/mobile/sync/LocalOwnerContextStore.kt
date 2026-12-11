package com.glafira.mobile.sync

import android.content.Context
import java.util.UUID

/**
 * Stable local queue partition for the single Stage 1 owner profile.
 * This identifier is not an authentication credential; Core authorization still
 * comes exclusively from the currently approved server-issued device session.
 */
class LocalOwnerContextStore(context: Context) {
    private val appContext = context.applicationContext
    private val preferences = appContext.getSharedPreferences(PREFERENCES, Context.MODE_PRIVATE)

    fun loadOwnerId(): String? = preferences.getString(OWNER_ID, null)?.takeIf(OWNER_ID_PATTERN::matches)

    fun getOrCreateOwnerId(): String {
        loadOwnerId()?.let { return it }
        val created = UUID.randomUUID().toString()
        check(preferences.edit().putString(OWNER_ID, created).commit()) {
            "Unable to persist local owner context"
        }
        return created
    }

    /** Logout clears only the local queue partition; durable outbox rows are retained. */
    fun clear() {
        OutboxSyncScheduler.cancel(appContext)
        DeviceApprovalStore(appContext).clear()
        check(preferences.edit().remove(OWNER_ID).commit()) {
            "Unable to clear local owner context"
        }
    }

    companion object {
        private const val PREFERENCES = "glafira_local_owner_context"
        private const val OWNER_ID = "owner_id"
        private val OWNER_ID_PATTERN = Regex("^[0-9a-fA-F-]{36}$")
    }
}
