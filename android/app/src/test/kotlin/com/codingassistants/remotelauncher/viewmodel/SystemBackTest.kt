package com.codingassistants.remotelauncher.viewmodel

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SystemBackTest {
    @Test
    fun innerScreensReturnToThePreviousScreen() {
        assertEquals(Screen.Dashboard, backDestination(Screen.ModelSelection, true))
        assertEquals(Screen.ModelSelection, backDestination(Screen.TaskExecution, true))
        assertEquals(Screen.Dashboard, backDestination(Screen.SnapshotRestore, true))
        assertEquals(Screen.Connection, backDestination(Screen.SnapshotRestore, false))
    }

    @Test
    fun innerScreenBackDoesNotDisconnect() {
        val connected =
            listOf(
                Screen.ModelSelection,
                Screen.TaskExecution,
                Screen.SnapshotRestore,
            )
        for (screen in connected) {
            val action = systemBack(screen, true)
            assertEquals(true, action is SystemBack.Navigate)
        }
    }

    @Test
    fun dashboardConfirmsAndConnectionLeavesTheApp() {
        assertEquals(SystemBack.ConfirmDisconnect, systemBack(Screen.Dashboard, true))
        assertEquals(SystemBack.LeaveApp, systemBack(Screen.Connection, false))
        assertNull(backDestination(Screen.Dashboard, true))
        assertNull(backDestination(Screen.Connection, true))
    }
}
