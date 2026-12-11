//! S6 Danger-zone confirmation and hard-delete operations for ca tui (T5 / #139).
//!
//! Enforces the desktop confirmation contract:
//! - Cancel-first focus (cancellation never touches data).
//! - Typed target name verification before destructive actions become confirmable.
//! - Amber treatment for recoverable operations (reset overrides).
//! - Red treatment for irreversible hard-purges (transcript, memories, all data, delete profile).

use crate::control::Control;
use std::path::Path;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DangerAction {
    ResetWorkspaceOverrides,
    PurgeTranscript,
    PurgeMemories,
    PurgeAllData,
    DeleteProfile(String),
}

impl DangerAction {
    pub fn is_red(&self) -> bool {
        !matches!(self, Self::ResetWorkspaceOverrides)
    }

    pub fn title(&self) -> &'static str {
        match self {
            Self::ResetWorkspaceOverrides => "Reset Workspace Overrides",
            Self::PurgeTranscript => "Purge Workspace Transcript",
            Self::PurgeMemories => "Purge Workspace Memories",
            Self::PurgeAllData => "Purge All Workspace Data",
            Self::DeleteProfile(_) => "Delete Provider Profile",
        }
    }

    pub fn description(&self, target_label: &str) -> String {
        match self {
            Self::ResetWorkspaceOverrides => format!(
                "Clears configuration-policy, retention, export/linking, default-session, and harness-profile overrides for {target_label}, reverting them to global defaults. Recoverable."
            ),
            Self::PurgeTranscript => format!(
                "Permanently deletes every message recorded against {target_label} — all kinds and statuses. Irreversible: rows are hard-deleted, not cancelled."
            ),
            Self::PurgeMemories => format!(
                "Permanently deletes every memory recorded against {target_label} — all tiers, including non-stale rows. Irreversible."
            ),
            Self::PurgeAllData => format!(
                "Permanently deletes transcript messages AND memories for {target_label} as an atomic unit with a single audit event. Irreversible."
            ),
            Self::DeleteProfile(name) => format!(
                "Permanently deletes global named provider profile '{name}'. Workspaces using it fall back to global default. Irreversible."
            ),
        }
    }

    pub fn confirm_label(&self) -> &'static str {
        match self {
            Self::ResetWorkspaceOverrides => "Confirm Reset",
            Self::PurgeTranscript => "Confirm Purge Transcript",
            Self::PurgeMemories => "Confirm Purge Memories",
            Self::PurgeAllData => "Confirm Purge All Data",
            Self::DeleteProfile(_) => "Confirm Delete Profile",
        }
    }

    pub fn cancel_label(&self) -> &'static str {
        match self {
            Self::ResetWorkspaceOverrides => "Cancel (Keep Overrides)",
            Self::PurgeTranscript => "Cancel (Keep Transcript)",
            Self::PurgeMemories => "Cancel (Keep Memories)",
            Self::PurgeAllData => "Cancel (Keep Data)",
            Self::DeleteProfile(_) => "Cancel (Keep Profile)",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum DangerButton {
    #[default]
    Cancel,
    Confirm,
}

#[derive(Debug, Default)]
pub struct DangerModalState {
    pub is_open: bool,
    pub action: Option<DangerAction>,
    pub target_name: String,
    pub input_text: String,
    pub focused_button: DangerButton,
    pub error_message: Option<String>,
}

impl DangerModalState {
    pub fn open(&mut self, action: DangerAction, target_name: String) {
        self.is_open = true;
        self.action = Some(action);
        self.target_name = target_name;
        self.input_text.clear();
        self.focused_button = DangerButton::Cancel; // Cancel-first by contract!
        self.error_message = None;
    }

    pub fn close(&mut self) {
        self.is_open = false;
        self.action = None;
        self.target_name.clear();
        self.input_text.clear();
        self.error_message = None;
    }

    pub fn is_matched(&self) -> bool {
        self.input_text.trim() == self.target_name.trim()
    }

    pub fn toggle_button(&mut self) {
        self.focused_button = match self.focused_button {
            DangerButton::Cancel => DangerButton::Confirm,
            DangerButton::Confirm => DangerButton::Cancel,
        };
    }

    pub fn execute(
        &mut self,
        store: &dyn Control,
        workspace: Option<&Path>,
    ) -> Result<String, anyhow::Error> {
        if !self.is_matched() {
            let msg = format!("Type \"{}\" exactly to confirm.", self.target_name);
            self.error_message = Some(msg.clone());
            anyhow::bail!(msg);
        }

        let action = self
            .action
            .clone()
            .ok_or_else(|| anyhow::anyhow!("No active danger action"))?;
        let workspace = || {
            workspace
                .map(|ws| ws.display().to_string())
                .ok_or_else(|| anyhow::anyhow!("No workspace selected"))
        };

        let result_msg = match action {
            DangerAction::ResetWorkspaceOverrides => {
                // One control call resets every override field and the
                // per-harness profile/model/effort picks, with one audit row.
                store.reset_workspace_overrides(&workspace()?)?;
                format!(
                    "All workspace overrides reset to global defaults for {}.",
                    self.target_name
                )
            }
            DangerAction::PurgeTranscript => {
                let deleted = store.purge_workspace_transcript(&workspace()?)?;
                format!(
                    "Purged {deleted} transcript message(s) for {}.",
                    self.target_name
                )
            }
            DangerAction::PurgeMemories => {
                let deleted = store.purge_workspace_memories(&workspace()?)?;
                format!("Purged {deleted} memory item(s) for {}.", self.target_name)
            }
            DangerAction::PurgeAllData => {
                let report = store.purge_workspace_data(&workspace()?)?;
                format!(
                    "Purged {} transcript message(s) and {} memory item(s) for {}.",
                    report.messages, report.memories, self.target_name
                )
            }
            DangerAction::DeleteProfile(profile_name) => {
                store.remove_profile(&profile_name)?;
                format!("Provider profile '{profile_name}' permanently deleted.")
            }
        };

        self.close();
        Ok(result_msg)
    }
}
