package com.codingassistants.remotelauncher.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.width
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.dp
import com.codingassistants.remotelauncher.network.AgentResources
import com.codingassistants.remotelauncher.network.RoleConfig

@Composable
fun RoleResourcePickers(
    role: RoleConfig,
    resources: AgentResources,
    onUpdate: (RoleConfig) -> Unit,
) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        ResourceDropdown(
            label = "Prompt",
            noneLabel = "Default",
            value = role.config.prompt_file,
            options = resources.prompts,
            onSelect = { onUpdate(role.copy(config = role.config.copy(prompt_file = it))) },
        )
        ResourceDropdown(
            label = "Rule",
            noneLabel = "None",
            value = role.config.rule_file,
            options = resources.rules,
            onSelect = { onUpdate(role.copy(config = role.config.copy(rule_file = it))) },
        )
        ResourceDropdown(
            label = "Workflow",
            noneLabel = "None",
            value = role.config.workflow_file,
            options = resources.workflows,
            onSelect = { onUpdate(role.copy(config = role.config.copy(workflow_file = it))) },
        )
        ResourceDropdown(
            label = "Skill",
            noneLabel = "None",
            value = role.config.skill_file,
            options = resources.skills,
            onSelect = { onUpdate(role.copy(config = role.config.copy(skill_file = it))) },
        )
    }
}

@Composable
private fun ResourceDropdown(
    label: String,
    noneLabel: String,
    value: String?,
    options: List<String>,
    onSelect: (String?) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    val display = value?.substringAfterLast('/') ?: noneLabel

    AnchoredDropdown(
        label = label,
        value = display,
        expanded = expanded,
        onExpandedChange = { expanded = it },
    ) {
        DropdownMenuItem(
            text = { Text(noneLabel) },
            onClick = {
                onSelect(null)
                expanded = false
            },
        )
        options.forEach { path ->
            DropdownMenuItem(
                text = { Text(path.substringAfterLast('/')) },
                onClick = {
                    onSelect(path)
                    expanded = false
                },
            )
        }
    }
}

/**
 * Text-field anchor plus a window [DropdownMenu].
 *
 * `ExposedDropdownMenu` on Material3 1.2 measures inside the parent item.
 * On Configure Agents that parent is a scrolling column, so the menu's max
 * height comes back as 0: the field animates open and no rows are drawn
 * (#208). A popup menu is measured against the window instead.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun AnchoredDropdown(
    label: String,
    value: String,
    expanded: Boolean,
    onExpandedChange: (Boolean) -> Unit,
    readOnly: Boolean = true,
    onValueChange: (String) -> Unit = {},
    placeholder: String? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    var menuWidthPx by remember { mutableStateOf(0) }
    val density = LocalDensity.current
    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = onExpandedChange,
    ) {
        OutlinedTextField(
            value = value,
            onValueChange = onValueChange,
            readOnly = readOnly,
            label = { Text(label) },
            placeholder = placeholder?.let { text -> { Text(text) } },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier =
                Modifier
                    .fillMaxWidth()
                    .menuAnchor()
                    .onSizeChanged { menuWidthPx = it.width },
        )
        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { onExpandedChange(false) },
            modifier =
                if (menuWidthPx > 0) {
                    Modifier.width(with(density) { menuWidthPx.toDp() })
                } else {
                    Modifier
                },
            content = content,
        )
    }
}
