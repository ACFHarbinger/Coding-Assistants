package com.codingassistants.remotelauncher.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.codingassistants.remotelauncher.network.AgentResources
import com.codingassistants.remotelauncher.network.ProviderCatalog
import com.codingassistants.remotelauncher.network.RoleConfig
import com.codingassistants.remotelauncher.viewmodel.AppState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ModelSelectionScreen(
    state: AppState,
    onUpdateRole: (Int, RoleConfig) -> Unit,
    onAddRole: () -> Unit,
    onRemoveRole: (Int) -> Unit,
    onNext: () -> Unit,
    onBack: () -> Unit,
) {
    BackHandler {
        onBack()
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Configure Agents") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back")
                    }
                },
            )
        },
        bottomBar = {
            Surface(tonalElevation = 3.dp) {
                Row(
                    modifier =
                        Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    OutlinedButton(
                        onClick = onAddRole,
                        modifier = Modifier.weight(1f),
                    ) {
                        Icon(Icons.Default.Add, contentDescription = null)
                        Spacer(Modifier.width(8.dp))
                        Text("Add Role")
                    }

                    Spacer(Modifier.width(16.dp))

                    Button(
                        onClick = onNext,
                        modifier = Modifier.weight(1f),
                        enabled = state.selectedRoles.isNotEmpty(),
                    ) {
                        Text("Next")
                        Spacer(Modifier.width(8.dp))
                        Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null)
                    }
                }
            }
        },
    ) { padding ->
        Column(
            modifier =
                Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(horizontal = 16.dp)
                    .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Spacer(Modifier.height(8.dp))
            state.selectedRoles.forEachIndexed { index, role ->
                RoleCard(
                    role = role,
                    availableModels = state.availableModels,
                    resources = state.agentResources,
                    onUpdate = { onUpdateRole(index, it) },
                    onRemove = { onRemoveRole(index) },
                )
            }
            Spacer(Modifier.height(8.dp))
        }
    }
}

@Composable
fun RoleCard(
    role: RoleConfig,
    availableModels: Map<String, List<String>>,
    resources: AgentResources,
    onUpdate: (RoleConfig) -> Unit,
    onRemove: () -> Unit,
) {
    var providerExpanded by remember { mutableStateOf(false) }
    var modelExpanded by remember { mutableStateOf(false) }

    val providerOptions =
        remember(availableModels, role.config.provider) {
            ProviderCatalog.providerChoices(availableModels, role.config.provider)
        }

    Card(
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OutlinedTextField(
                    value = role.name,
                    onValueChange = { onUpdate(role.copy(name = it)) },
                    label = { Text("Role name") },
                    singleLine = true,
                    modifier = Modifier.weight(1f),
                )
                IconButton(onClick = onRemove) {
                    Icon(
                        Icons.Default.Delete,
                        contentDescription = "Remove",
                        tint = MaterialTheme.colorScheme.error,
                    )
                }
            }

            Spacer(Modifier.height(12.dp))

            AnchoredDropdown(
                label = "Provider",
                value = ProviderCatalog.displayName(role.config.provider),
                expanded = providerExpanded,
                onExpandedChange = { providerExpanded = it },
            ) {
                providerOptions.forEach { provider ->
                    DropdownMenuItem(
                        text = { Text(ProviderCatalog.displayName(provider)) },
                        onClick = {
                            val models = ProviderCatalog.modelsFor(availableModels, provider)
                            val keepModel =
                                role.config.model.takeIf { model ->
                                    model.isNotBlank() && (models.isEmpty() || model in models)
                                }
                            onUpdate(
                                role.copy(
                                    config =
                                        role.config.copy(
                                            provider = provider,
                                            model = keepModel ?: models.firstOrNull() ?: role.config.model,
                                        ),
                                ),
                            )
                            providerExpanded = false
                        },
                    )
                }
            }

            Spacer(Modifier.height(8.dp))

            val currentProviderModels = ProviderCatalog.modelsFor(availableModels, role.config.provider)
            AnchoredDropdown(
                label = "Model",
                value = role.config.model,
                expanded = modelExpanded,
                onExpandedChange = { modelExpanded = it },
                readOnly = false,
                onValueChange = { typed ->
                    onUpdate(role.copy(config = role.config.copy(model = typed)))
                },
                placeholder = "Type a model name",
            ) {
                currentProviderModels.forEach { model ->
                    DropdownMenuItem(
                        text = { Text(model) },
                        onClick = {
                            onUpdate(role.copy(config = role.config.copy(model = model)))
                            modelExpanded = false
                        },
                    )
                }
            }

            Spacer(Modifier.height(8.dp))

            RoleResourcePickers(
                role = role,
                resources = resources,
                onUpdate = onUpdate,
            )
        }
    }
}
