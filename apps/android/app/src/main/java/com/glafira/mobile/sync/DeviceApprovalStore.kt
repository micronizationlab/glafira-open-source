package com.glafira.mobile.sync

import android.content.Context
import com.glafira.mobile.bridge.BridgeConnection

/**
 * Non-secret scheduling hint written only after a successful server-issued
 * device session. The job always reissues/revalidates the session before writes.
 */
class DeviceApprovalStore(context: Context) {
    private val preferences = context.applicationContext.getSharedPreferences(
        PREFERENCES,
        Context.MODE_PRIVATE,
    )

    fun recordSession(connection: BridgeConnection, scopes: Set<String>) {
        if (OPERATIONS_WRITE_SCOPE in scopes) {
            check(
                preferences.edit()
                    .putString(APPROVED_DEVICE_ID, connection.deviceId)
                    .putBoolean(OPERATIONS_WRITE_APPROVED, true)
                    .commit()
            ) { "Unable to persist non-secret device approval state" }
        } else {
            clear()
        }
    }

    fun isApprovedForOperations(deviceId: String): Boolean =
        preferences.getString(APPROVED_DEVICE_ID, null) == deviceId &&
            preferences.getBoolean(OPERATIONS_WRITE_APPROVED, false)

    fun clearForDevice(deviceId: String) {
        if (preferences.getString(APPROVED_DEVICE_ID, null) == deviceId) clear()
    }

    fun clear() {
        check(preferences.edit().clear().commit()) { "Unable to clear local device approval state" }
    }

    companion object {
        const val OPERATIONS_WRITE_SCOPE = "device:operations:write"
        private const val PREFERENCES = "glafira_device_approval"
        private const val APPROVED_DEVICE_ID = "approved_device_id"
        private const val OPERATIONS_WRITE_APPROVED = "operations_write_approved"
    }
}
