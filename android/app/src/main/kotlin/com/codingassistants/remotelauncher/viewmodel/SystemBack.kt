package com.codingassistants.remotelauncher.viewmodel

/**
 * System Back for the companion app (#211).
 *
 * Inner screens pop to the previous screen and do not drop the server
 * connection. The in-session root confirms before disconnect. The signed-out
 * connection screen does not consume Back, so the activity can leave.
 */
sealed class SystemBack {
    data class Navigate(
        val screen: Screen,
    ) : SystemBack()

    object ConfirmDisconnect : SystemBack()

    object LeaveApp : SystemBack()
}

fun systemBack(
    screen: Screen,
    isConnected: Boolean,
): SystemBack =
    when (screen) {
        Screen.Connection -> SystemBack.LeaveApp
        Screen.Dashboard -> SystemBack.ConfirmDisconnect
        Screen.ModelSelection -> SystemBack.Navigate(Screen.Dashboard)
        Screen.TaskExecution -> SystemBack.Navigate(Screen.ModelSelection)
        Screen.SnapshotRestore ->
            SystemBack.Navigate(
                if (isConnected) Screen.Dashboard else Screen.Connection,
            )
    }

/** In-app screen to show, or null when Back is a confirm or an app exit. */
fun backDestination(
    screen: Screen,
    isConnected: Boolean,
): Screen? =
    when (val action = systemBack(screen, isConnected)) {
        is SystemBack.Navigate -> action.screen
        SystemBack.ConfirmDisconnect, SystemBack.LeaveApp -> null
    }
