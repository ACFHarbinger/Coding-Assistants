//! Malformed settings resilience and backup recovery for ca tui (T5 / #139).
//!
//! When `settings.toml` is malformed or unreadable, ca tui starts safely
//! on defaults and offers a keyboard-driven prompt to restore from a selected
//! last-known-good backup or quarantine and reset.

use crate::control::{Control, LoadStatus};

#[derive(Debug, Default)]
pub struct RecoveryModalState {
    pub is_open: bool,
    pub reason: String,
    pub selected_backup_index: usize,
    pub error_message: Option<String>,
}

impl RecoveryModalState {
    pub fn check_load_status(&mut self, status: &LoadStatus) {
        match status {
            LoadStatus::Invalid { reason } => {
                self.is_open = true;
                self.reason = format!("Invalid settings format: {reason}");
            }
            LoadStatus::Unreadable { reason } => {
                self.is_open = true;
                self.reason = format!("Unreadable settings file: {reason}");
            }
            _ => {
                self.is_open = false;
            }
        }
    }

    pub fn close(&mut self) {
        self.is_open = false;
        self.error_message = None;
    }

    pub fn select_next_backup(&mut self, total: usize) {
        if total > 0 {
            self.selected_backup_index = (self.selected_backup_index + 1) % total;
        }
    }

    pub fn select_prev_backup(&mut self, total: usize) {
        if total > 0 {
            if self.selected_backup_index == 0 {
                self.selected_backup_index = total - 1;
            } else {
                self.selected_backup_index -= 1;
            }
        }
    }

    /// Restore the selected backup (by file name) through control.
    pub fn restore_selected(
        &mut self,
        store: &dyn Control,
        backups: &[String],
    ) -> Result<String, anyhow::Error> {
        let backup = backups
            .get(self.selected_backup_index)
            .ok_or_else(|| anyhow::anyhow!("No backup selected"))?;

        let restored = store.restore_settings_backup(backup)?;
        self.close();
        Ok(restored)
    }

    /// Move the unusable `settings.toml` aside and start from defaults.
    pub fn quarantine_and_reset(&mut self, store: &dyn Control) -> Result<String, anyhow::Error> {
        let quarantined = store.quarantine_settings()?;
        self.close();
        Ok(quarantined)
    }
}
