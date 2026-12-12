package com.rogueplay.remote.viewmodel

sealed class Screen {
    object Connection : Screen()

    object Dashboard : Screen()

    object Jobs : Screen()

    object Questions : Screen()

    object Tasks : Screen()

    object SubmitTask : Screen()
}

/**
 * System Back behaviour for Rogue Play Remote.
 *
 * Inner screens return to Dashboard without dropping the session.
 * Dashboard confirms before disconnecting. Connection lets Android leave the app.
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
        Screen.Dashboard -> if (isConnected) SystemBack.ConfirmDisconnect else SystemBack.LeaveApp
        Screen.Jobs, Screen.Questions, Screen.Tasks, Screen.SubmitTask ->
            SystemBack.Navigate(if (isConnected) Screen.Dashboard else Screen.Connection)
    }

fun backDestination(
    screen: Screen,
    isConnected: Boolean,
): Screen? =
    when (val action = systemBack(screen, isConnected)) {
        is SystemBack.Navigate -> action.screen
        SystemBack.ConfirmDisconnect, SystemBack.LeaveApp -> null
    }
