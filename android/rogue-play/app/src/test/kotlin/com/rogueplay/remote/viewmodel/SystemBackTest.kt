package com.rogueplay.remote.viewmodel

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SystemBackTest {
    @Test
    fun connectionLeavesApp() {
        assertEquals(SystemBack.LeaveApp, systemBack(Screen.Connection, isConnected = false))
        assertNull(backDestination(Screen.Connection, isConnected = false))
    }

    @Test
    fun dashboardConfirmsDisconnectWhenConnected() {
        assertEquals(SystemBack.ConfirmDisconnect, systemBack(Screen.Dashboard, isConnected = true))
        assertNull(backDestination(Screen.Dashboard, isConnected = true))
    }

    @Test
    fun innerScreensReturnToDashboardWhenConnected() {
        assertEquals(Screen.Dashboard, backDestination(Screen.Jobs, isConnected = true))
        assertEquals(Screen.Dashboard, backDestination(Screen.Questions, isConnected = true))
        assertEquals(Screen.Dashboard, backDestination(Screen.Tasks, isConnected = true))
        assertEquals(Screen.Dashboard, backDestination(Screen.SubmitTask, isConnected = true))
    }

    @Test
    fun innerScreensReturnToConnectionWhenDisconnected() {
        assertEquals(Screen.Connection, backDestination(Screen.Jobs, isConnected = false))
        assertEquals(Screen.Connection, backDestination(Screen.Questions, isConnected = false))
        assertEquals(Screen.Connection, backDestination(Screen.Tasks, isConnected = false))
    }
}
