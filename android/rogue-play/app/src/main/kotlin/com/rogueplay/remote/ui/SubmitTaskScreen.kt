package com.rogueplay.remote.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.rogueplay.remote.viewmodel.AppState

private val AGENT_HANDLES = listOf("any", "claude", "gemini", "codex", "grok", "kimi", "mistral")

@Composable
fun SubmitTaskScreen(
    state: AppState,
    onSubmit: (title: String, body: String, taskId: String, assignee: String) -> Unit,
    onBack: () -> Unit,
) {
    var title by remember { mutableStateOf("") }
    var taskId by remember { mutableStateOf("") }
    var selectedAgent by remember { mutableStateOf("any") }
    var body by remember { mutableStateOf("") }

    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = "Submit Bus Task",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
            )
            OutlinedButton(onClick = onBack) { Text("Back") }
        }

        state.errorMessage?.let { err ->
            Spacer(modifier = Modifier.height(8.dp))
            Text(text = err, color = MaterialTheme.colorScheme.error)
        }

        Spacer(modifier = Modifier.height(16.dp))
        Text(text = "Assign to agent", style = MaterialTheme.typography.labelLarge)
        Spacer(modifier = Modifier.height(6.dp))
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            AGENT_HANDLES.take(4).forEach { agent ->
                FilterChip(
                    selected = selectedAgent == agent,
                    onClick = { selectedAgent = agent },
                    label = { Text(agent) },
                )
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            AGENT_HANDLES.drop(4).forEach { agent ->
                FilterChip(
                    selected = selectedAgent == agent,
                    onClick = { selectedAgent = agent },
                    label = { Text(agent) },
                )
            }
        }

        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
            value = taskId,
            onValueChange = { taskId = it },
            label = { Text("Task ID (optional, auto-generated if blank)") },
            placeholder = { Text("e.g. Q6 or T-0501") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )

        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Task title") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
        )

        Spacer(modifier = Modifier.height(12.dp))
        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Brief / instructions (Markdown)") },
            modifier = Modifier.fillMaxWidth().weight(1f),
            minLines = 4,
        )

        Spacer(modifier = Modifier.height(16.dp))
        Button(
            onClick = {
                val assignee = if (selectedAgent == "any") "" else selectedAgent
                onSubmit(title, body, taskId, assignee)
            },
            modifier = Modifier.fillMaxWidth().height(52.dp),
            enabled = title.isNotBlank() && !state.isBusy,
        ) {
            Text(if (state.isBusy) "Submitting…" else "Post Task to Agent Bus")
        }
    }
}
