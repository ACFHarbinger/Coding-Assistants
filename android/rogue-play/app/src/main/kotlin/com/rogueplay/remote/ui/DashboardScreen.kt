package com.rogueplay.remote.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.rogueplay.remote.viewmodel.AppState

@Composable
fun DashboardScreen(
    state: AppState,
    onRefresh: () -> Unit,
    onOpenJobs: () -> Unit,
    onOpenQuestions: () -> Unit,
    onOpenTasks: () -> Unit,
    onOpenSubmitTask: () -> Unit,
    onDisconnect: () -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column {
                Text(
                    text = "Rogue Play Remote",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                )
                Text(
                    text = "${state.serverHost} (${state.serviceName.ifBlank { "connected" }})",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onRefresh, enabled = !state.isBusy) { Text("Refresh") }
                OutlinedButton(onClick = onDisconnect) { Text("Disconnect") }
            }
        }

        state.errorMessage?.let { err ->
            Spacer(modifier = Modifier.height(8.dp))
            Text(text = err, color = MaterialTheme.colorScheme.error)
        }

        Spacer(modifier = Modifier.height(16.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Button(onClick = onOpenQuestions, modifier = Modifier.weight(1f)) {
                Text("Questions (${state.waitingQuestionsCount})")
            }
            Button(onClick = onOpenTasks, modifier = Modifier.weight(1f)) {
                Text("Tasks (${state.openTasksCount})")
            }
            Button(onClick = onOpenJobs, modifier = Modifier.weight(1f)) {
                Text("Jobs (${state.jobs.size})")
            }
        }

        Spacer(modifier = Modifier.height(8.dp))
        OutlinedButton(
            onClick = onOpenSubmitTask,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("+ Submit Bus Task")
        }

        Spacer(modifier = Modifier.height(16.dp))
        Text(
            text = "GPU Slots",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
        )
        Spacer(modifier = Modifier.height(8.dp))
        if (state.gpuSlots.isEmpty()) {
            Text("No GPU slot data.", color = MaterialTheme.colorScheme.onSurfaceVariant)
        } else {
            state.gpuSlots.forEach { slot ->
                Card(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            text =
                                "GPU ${slot.slot}: ${slot.state}" +
                                    (slot.holder?.let { " by $it" } ?: ""),
                            fontWeight = FontWeight.Medium,
                        )
                        slot.title?.takeIf { it.isNotBlank() }?.let {
                            Text(it, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(16.dp))
        Text(
            text = "Agent Bus Board (${state.board.size})",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
        )
        Spacer(modifier = Modifier.height(8.dp))
        LazyColumn(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(state.board) { item ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            text = "${item.task} [${item.status}]",
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(text = item.title, style = MaterialTheme.typography.bodyMedium)
                        Text(
                            text = "Assignee: ${item.assignee ?: item.from.ifBlank { "unassigned" }}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}
