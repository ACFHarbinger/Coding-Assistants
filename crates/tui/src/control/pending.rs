//! Calls CA control has no route for yet. Each goes to the path proposed in
//! [`PROPOSED_ROUTES`]; while control answers that path with its router's
//! `404 not found` (or 405), the call fails with
//! `ControlError::NotAvailable(<name>)`, shown as
//! "not available from control yet: <name>".
//!
//! None of these had a Tauri command: the TUI called `hub::SettingsStore`
//! directly. `PATCH /ca/settings` (`settings_update`) reads only
//! `patch.backup_retention`, so it cannot carry the `[tui]` preferences.
//! A route is expected to write the settings audit row itself, as the Tauri
//! settings commands did. The settings routes control does serve are called
//! from `mod.rs`.

use super::{ControlResult, EffectiveSettings, HttpControl, TuiPatch};
use serde_json::json;

/// `(name, method, path, body)` of every proposed route, for the settings lane.
pub const PROPOSED_ROUTES: &[(&str, &str, &str, &str)] = &[
    ("settings_update_tui", "PATCH", "/ca/settings/tui", "{prefix_chord?, unicode_fallback?, bell_notification?, high_contrast?} -> EffectiveSettings"),
    ("settings_reset_workspace_overrides", "POST", "/ca/settings/danger/reset-workspace", "{workspace} -> EffectiveSettings"),
    ("settings_list_backups", "GET", "/ca/settings/backups", "-> [file name]"),
    ("settings_restore_backup", "POST", "/ca/settings/backups/restore", "{name} -> file name"),
    ("settings_quarantine", "POST", "/ca/settings/quarantine", "-> quarantined file name"),
];

pub(super) fn list_settings_backups(c: &HttpControl) -> ControlResult<Vec<String>> {
    c.client()
        .get("settings_list_backups", "/ca/settings/backups", &[])
}

pub(super) fn update_tui_settings(
    c: &HttpControl,
    patch: &TuiPatch,
) -> ControlResult<EffectiveSettings> {
    let body = serde_json::to_value(patch).unwrap_or_else(|_| json!({}));
    c.client().send(
        "settings_update_tui",
        "PATCH",
        "/ca/settings/tui",
        &[],
        Some(&body),
    )
}

/// One call for the whole reset (the TUI cleared every workspace field and the
/// per-harness profile, model and effort overrides in one save and one
/// `workspace-overrides` audit row). Composing it from `reset-field` and the
/// three per-harness DELETE routes would save, back up and audit once per field.
pub(super) fn reset_workspace_overrides(
    c: &HttpControl,
    workspace: &str,
) -> ControlResult<EffectiveSettings> {
    let body = json!({"workspace": workspace});
    c.client().send(
        "settings_reset_workspace_overrides",
        "POST",
        "/ca/settings/danger/reset-workspace",
        &[],
        Some(&body),
    )
}

pub(super) fn restore_settings_backup(c: &HttpControl, name: &str) -> ControlResult<String> {
    let body = json!({"name": name});
    c.client().send(
        "settings_restore_backup",
        "POST",
        "/ca/settings/backups/restore",
        &[],
        Some(&body),
    )
}

pub(super) fn quarantine_settings(c: &HttpControl) -> ControlResult<String> {
    c.client().send(
        "settings_quarantine",
        "POST",
        "/ca/settings/quarantine",
        &[],
        None,
    )
}
