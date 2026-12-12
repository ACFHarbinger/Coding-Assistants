package com.rogueplay.remote.ui

import androidx.compose.foundation.clickable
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
fun JobsScreen(
    state: AppState,
    onRefresh: () -> Unit,
    onSelectJob: (String) -> Unit,
    onBack: () -> Unit,
) {
    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = "Jobs (${state.jobs.size}) · Workbench (${state.workbenchRuns.size})",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = onRefresh) { Text("Refresh") }
                OutlinedButton(onClick = onBack) { Text("Back") }
            }
        }

        state.selectedJob?.let { job ->
            Spacer(modifier = Modifier.height(10.dp))
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(
                        text = "Selected: ${job.id} [${job.status}]",
                        fontWeight = FontWeight.SemiBold,
                    )
                    Text(
                        text = "Workflow: ${job.workflow} · Asset: ${job.assetId.ifBlank { "-" }}",
                        style = MaterialTheme.typography.bodySmall,
                    )
                    if (job.note.isNotBlank()) {
                        Text(text = "Note: ${job.note}", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        LazyColumn(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(state.jobs, key = { it.id }) { job ->
                Card(
                    modifier =
                        Modifier
                            .fillMaxWidth()
                            .clickable { onSelectJob(job.id) },
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(
                            text = "${job.workflow} [${job.status}]",
                            fontWeight = FontWeight.SemiBold,
                        )
                        Text(
                            text = "${job.id} · ${job.created}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}
