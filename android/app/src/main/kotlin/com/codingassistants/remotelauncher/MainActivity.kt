package com.codingassistants.remotelauncher

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import com.codingassistants.remotelauncher.ui.ConnectionScreen
import com.codingassistants.remotelauncher.ui.DashboardScreen
import com.codingassistants.remotelauncher.ui.ModelSelectionScreen
import com.codingassistants.remotelauncher.ui.SnapshotScreen
import com.codingassistants.remotelauncher.ui.TaskExecutionScreen
import com.codingassistants.remotelauncher.viewmodel.MainViewModel
import com.codingassistants.remotelauncher.viewmodel.Screen
import com.codingassistants.remotelauncher.viewmodel.SnapshotRestoreViewModel
import com.codingassistants.remotelauncher.viewmodel.backDestination

class MainActivity : ComponentActivity() {
    private val viewModel: MainViewModel by viewModels()
    private val snapshotViewModel: SnapshotRestoreViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            RemoteLauncherTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background,
                ) {
                    val state by viewModel.state.collectAsState()
                    val snapshotState by snapshotViewModel.state.collectAsState()

                    when (state.currentScreen) {
                        is Screen.Connection ->
                            ConnectionScreen(
                                state = state,
                                onConnect = { host, token -> viewModel.connectToServer(host, token) },
                                onOpenSnapshot = { viewModel.navigateTo(Screen.SnapshotRestore) },
                            )
                        is Screen.Dashboard ->
                            DashboardScreen(
                                state = state,
                                onResolveWake = { wakeId, approve -> viewModel.resolveWake(wakeId, approve) },
                                onRefreshWakes = { viewModel.refreshWakes() },
                                onConfigureTask = { viewModel.fetchModelsAndNavigate() },
                                onDisconnect = { viewModel.disconnect() },
                                onReconnect = { viewModel.reconnect() },
                                onOpenSnapshot = { viewModel.navigateTo(Screen.SnapshotRestore) },
                            )
                        is Screen.ModelSelection ->
                            ModelSelectionScreen(
                                state = state,
                                onUpdateRole = { index, role -> viewModel.updateRole(index, role) },
                                onAddRole = { viewModel.addRole() },
                                onRemoveRole = { viewModel.removeRole(it) },
                                onNext = { viewModel.navigateTo(Screen.TaskExecution) },
                                onBack = { navigateBack(viewModel, Screen.ModelSelection, state.isConnected) },
                            )
                        is Screen.TaskExecution ->
                            TaskExecutionScreen(
                                state = state,
                                onUpdateTask = { viewModel.updateTask(it) },
                                onExecuteTask = { viewModel.executeTask() },
                                onCancelTask = { viewModel.cancelTask() },
                                onBack = { navigateBack(viewModel, Screen.TaskExecution, state.isConnected) },
                                onDisconnect = { viewModel.disconnect() },
                            )
                        is Screen.SnapshotRestore ->
                            SnapshotScreen(
                                state = snapshotState,
                                onRestore = { snapshotViewModel.restore() },
                                onBack = {
                                    navigateBack(
                                        viewModel,
                                        Screen.SnapshotRestore,
                                        state.isConnected,
                                    )
                                },
                            )
                    }
                }
            }
        }
    }
}

private fun navigateBack(
    viewModel: MainViewModel,
    screen: Screen,
    isConnected: Boolean,
) {
    val destination = backDestination(screen, isConnected) ?: return
    viewModel.navigateTo(destination)
}

@Composable
fun RemoteLauncherTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme =
            darkColorScheme(
                primary = Color(0xFFA855F7),
                secondary = Color(0xFF38BDF8),
                background = Color(0xFF0F172A),
                surface = Color(0xFF1E293B),
                surfaceVariant = Color(0xFF334155),
                onSurface = Color.White,
                onSurfaceVariant = Color.LightGray,
            ),
        content = content,
    )
}
