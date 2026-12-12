package com.rogueplay.remote.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Computer
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.rogueplay.remote.viewmodel.AppState
import com.rogueplay.remote.viewmodel.DEFAULT_CONTROL_PORT

private val ipv4 = Regex("""^(\d{1,3}\.){3}\d{1,3}$""")
private val hostname = Regex("""^[A-Za-z0-9][A-Za-z0-9.-]{0,253}$""")

fun isValidServerHost(input: String): Boolean {
    val trimmed =
        input
            .trim()
            .removePrefix("http://")
            .removePrefix("https://")
            .trimEnd('/')
    if (trimmed.isEmpty()) return false
    val host = trimmed.substringBefore(':')
    val portPart = if (trimmed.contains(':')) trimmed.substringAfter(':') else ""
    if (portPart.isNotEmpty()) {
        val port = portPart.toIntOrNull() ?: return false
        if (port !in 1..65535) return false
    }
    if (host.matches(ipv4)) {
        return host.split('.').all { it.toInt() in 0..255 }
    }
    return host.matches(hostname)
}

@Composable
fun ConnectionScreen(
    state: AppState,
    onConnect: (String, String) -> Unit,
) {
    var hostInput by remember(state.serverHost) { mutableStateOf(state.serverHost) }
    var tokenInput by remember(state.savedToken) { mutableStateOf(state.savedToken) }
    val valid = isValidServerHost(hostInput)

    Column(
        modifier =
            Modifier
                .fillMaxSize()
                .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Column(
            modifier = Modifier.widthIn(max = 520.dp).fillMaxWidth(),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Icon(
                imageVector = Icons.Default.Computer,
                contentDescription = "Control Server",
                modifier = Modifier.size(64.dp),
                tint = MaterialTheme.colorScheme.primary,
            )

            Spacer(modifier = Modifier.height(16.dp))

            Text(
                text = "Rogue Play Remote",
                style = MaterialTheme.typography.headlineLarge,
                fontWeight = FontWeight.Bold,
            )

            Text(
                text = "Control Server Monitor & Review",
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Spacer(modifier = Modifier.height(28.dp))

            OutlinedTextField(
                value = hostInput,
                onValueChange = { hostInput = it },
                label = { Text("Control server host") },
                placeholder = { Text("192.168.1.100:$DEFAULT_CONTROL_PORT") },
                supportingText = {
                    Text(
                        if (hostInput.isBlank()) {
                            "Enter LAN IP or hostname (port $DEFAULT_CONTROL_PORT by default)."
                        } else if (!valid) {
                            "Enter a valid IPv4 address or hostname (optional :port)."
                        } else {
                            "Connects over HTTP+JSON to /health."
                        },
                    )
                },
                isError = hostInput.isNotBlank() && !valid,
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
            )

            Spacer(modifier = Modifier.height(16.dp))

            OutlinedTextField(
                value = tokenInput,
                onValueChange = { tokenInput = it },
                label = { Text("Control Bearer token") },
                placeholder = { Text("Account token from /accounts") },
                supportingText = {
                    Text("Stored encrypted on this device; sent as Authorization: Bearer.")
                },
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
            )

            Spacer(modifier = Modifier.height(24.dp))

            Button(
                onClick = { onConnect(hostInput.trim(), tokenInput.trim()) },
                modifier = Modifier.fillMaxWidth().height(52.dp),
                enabled = valid && tokenInput.isNotBlank() && !state.isBusy,
            ) {
                Text(if (state.isBusy) "Connecting…" else "Connect")
            }

            state.errorMessage?.let { error ->
                Spacer(modifier = Modifier.height(16.dp))
                Card(
                    colors =
                        CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer,
                        ),
                ) {
                    SelectionContainer {
                        Text(
                            text = error,
                            modifier = Modifier.padding(16.dp),
                            color = MaterialTheme.colorScheme.onErrorContainer,
                        )
                    }
                }
            }
        }
    }
}
