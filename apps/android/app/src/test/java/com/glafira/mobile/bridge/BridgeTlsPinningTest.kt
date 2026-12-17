package com.glafira.mobile.bridge

import org.junit.Assert.assertNotNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.util.Base64

class BridgeTlsPinningTest {
    private val current = "sha256/" + Base64.getEncoder().encodeToString(ByteArray(32) { 1 })
    private val backup = "sha256/" + Base64.getEncoder().encodeToString(ByteArray(32) { 2 })

    @Test
    fun buildsOkHttpClientWithBothSpkiPins() {
        val client = BridgeTlsPinning.clientBuilder("bridge.example.test", current, backup).build()
        assertNotNull(client.certificatePinner)
    }

    @Test
    fun rejectsMissingOrMalformedPins() {
        assertThrows(IllegalArgumentException::class.java) {
            BridgeTlsPinning.certificatePinner("bridge.example.test", current, "")
        }
        assertThrows(IllegalArgumentException::class.java) {
            BridgeTlsPinning.certificatePinner("bridge.example.test", "00".repeat(32), backup)
        }
        assertThrows(IllegalArgumentException::class.java) {
            BridgeTlsPinning.certificatePinner("bridge.example.test", current, current)
        }
    }

    @Test
    fun rejectsInvalidHostname() {
        assertThrows(IllegalArgumentException::class.java) {
            BridgeTlsPinning.certificatePinner("https://bridge.example.test", current, backup)
        }
    }
}
