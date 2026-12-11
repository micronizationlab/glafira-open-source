package com.glafira.mobile

import android.app.Application
import android.content.Context
import com.glafira.mobile.sync.AndroidOutboxSyncRuntime
import com.glafira.mobile.sync.OutboxSyncRuntimeRegistry

class GlafiraApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        OutboxSyncRuntimeRegistry.factory = object : com.glafira.mobile.sync.OutboxSyncRuntimeFactory {
            override fun create(context: Context, ownerId: String, deviceId: String) =
                AndroidOutboxSyncRuntime(context, ownerId, deviceId)
        }
    }
}
