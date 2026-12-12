package com.rogueplay.remote

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import com.rogueplay.remote.ui.ConnectionScreen
import com.rogueplay.remote.ui.DashboardScreen
import com.rogueplay.remote.ui.JobsScreen
import com.rogueplay.remote.ui.QuestionsScreen
import com.rogueplay.remote.ui.SubmitTaskScreen
import com.rogueplay.remote.ui.TasksScreen
import com.rogueplay.remote.viewmodel.MainViewModel
import com.rogueplay.remote.viewmodel.Screen
import com.rogueplay.remote.viewmodel.SystemBack
import com.rogueplay.remote.viewmodel.systemBack

class MainActivity : ComponentActivity() {
    private val viewModel: MainViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            RoguePlayRemoteTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background,
                ) {
                    val state by viewModel.state.collectAsState()
                    var showDisconnectDialog by remember { mutableStateOf(false) }

                    val backAction = systemBack(state.currentScreen, state.isConnected)
                    BackHandler(enabled = backAction !is SystemBack.LeaveApp) {
                        when (backAction) {
                            is SystemBack.Navigate -> viewModel.navigateTo(backAction.screen)
                            SystemBack.ConfirmDisconnect -> showDisconnectDialog = true
                            SystemBack.LeaveApp -> Unit
                        }
                    }

                    if (showDisconnectDialog) {
                        AlertDialog(
                            onDismissRequest = { showDisconnectDialog = false },
                            title = { Text("Disconnect from control server?") },
                            text = { Text("You can reconnect any time with your saved host and token.") },
                            confirmButton = {
                                TextButton(
                                    onClick = {
                                        showDisconnectDialog = false
                                        viewModel.disconnect()
                                    },
                                ) {
                                    Text("Disconnect")
                                }
                            },
                            dismissButton = {
                                TextButton(onClick = { showDisconnectDialog = false }) {
                                    Text("Stay")
                                }
                            },
                        )
                    }

                    when (state.currentScreen) {
                        Screen.Connection ->
                            ConnectionScreen(
                                state = state,
                                onConnect = { host, token -> viewModel.connect(host, token) },
                            )
                        Screen.Dashboard ->
                            DashboardScreen(
                                state = state,
                                onRefresh = { viewModel.refreshAll() },
                                onOpenJobs = { viewModel.navigateTo(Screen.Jobs) },
                                onOpenQuestions = { viewModel.navigateTo(Screen.Questions) },
                                onOpenTasks = { viewModel.navigateTo(Screen.Tasks) },
                                onOpenSubmitTask = { viewModel.navigateTo(Screen.SubmitTask) },
                                onDisconnect = { viewModel.disconnect() },
                            )
                        Screen.Jobs ->
                            JobsScreen(
                                state = state,
                                onRefresh = { viewModel.refreshAll() },
                                onSelectJob = { viewModel.inspectJob(it) },
                                onBack = { viewModel.navigateTo(Screen.Dashboard) },
                            )
                        Screen.Questions ->
                            QuestionsScreen(
                                state = state,
                                onRefresh = { viewModel.refreshAll() },
                                onAnswer = { id, opt, note -> viewModel.answerQuestion(id, opt, note) },
                                onBack = { viewModel.navigateTo(Screen.Dashboard) },
                            )
                        Screen.Tasks ->
                            TasksScreen(
                                state = state,
                                onRefresh = { viewModel.refreshAll() },
                                onUpdateTask = { id, status, note ->
                                    viewModel.updateTaskStatus(id, status, note)
                                },
                                onBack = { viewModel.navigateTo(Screen.Dashboard) },
                            )
                        Screen.SubmitTask ->
                            SubmitTaskScreen(
                                state = state,
                                onSubmit = { title, body, taskId, assignee ->
                                    viewModel.submitBusTask(title, body, taskId, assignee)
                                },
                                onBack = { viewModel.navigateTo(Screen.Dashboard) },
                            )
                    }
                }
            }
        }
    }
}

@Composable
fun RoguePlayRemoteTheme(content: @Composable () -> Unit) {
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
