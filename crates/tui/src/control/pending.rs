//! Calls CA control has no route for yet. Each goes to the path proposed in
//! [`PROPOSED_ROUTES`]; while control answers that path with its router's
//! `404 not found` (or 405), the call fails with
//! `ControlError::NotAvailable(<name>)`, shown as
//! "not available from control yet: <name>".
//!
//! Where a Tauri command exists, the name and body follow it (snake_case Rust
//! argument names). The `[tui]` preferences, the backup list/restore and the
//! quarantine had no Tauri command: the TUI called `hub::SettingsStore`
//! directly. A route is expected to write the settings audit row itself, as
//! the Tauri settings commands did.

use super::{
    BudgetStatus, ControlResult, EffectiveSettings, HttpControl, ProfileSnapshot, TuiPatch,
};
use serde_json::json;

/// `(name, method, path, body)` of every proposed route, for the settings lane.
pub const PROPOSED_ROUTES: &[(&str, &str, &str, &str)] = &[
    ("settings_list_agent_budgets", "GET", "/ca/settings/agent-budgets", "-> [BudgetStatus]"),
    ("settings_update", "PATCH", "/ca/settings", "{workspace?, patch: {backup_retention}} -> EffectiveSettings"),
    ("settings_set_default_workspace", "PUT", "/ca/settings/default-workspace", "{workspace?} -> EffectiveSettings"),
    ("settings_set_default_session", "PUT", "/ca/settings/default-session", "{workspace?, session?} -> EffectiveSettings"),
    ("settings_set_workspace_default_profile", "PUT", "/ca/settings/workspace-profile", "{workspace, harness, profile} -> EffectiveSettings"),
    ("settings_remove_profile", "DELETE", "/ca/settings/profiles?name=", "-> [ProfileSnapshot]"),
    ("settings_update_tui", "PATCH", "/ca/settings/tui", "{prefix_chord?, unicode_fallback?, bell_notification?, high_contrast?} -> EffectiveSettings"),
    ("settings_reset_workspace_overrides", "POST", "/ca/settings/danger/reset-workspace", "{workspace} -> EffectiveSettings"),
    ("settings_list_backups", "GET", "/ca/settings/backups", "-> [file name]"),
    ("settings_restore_backup", "POST", "/ca/settings/backups/restore", "{name} -> file name"),
    ("settings_quarantine", "POST", "/ca/settings/quarantine", "-> quarantined file name"),
];

pub(super) fn list_agent_budgets(c: &HttpControl) -> ControlResult<Vec<BudgetStatus>> {
    c.client().get(
        "settings_list_agent_budgets",
        "/ca/settings/agent-budgets",
        &[],
    )
}

pub(super) fn list_settings_backups(c: &HttpControl) -> ControlResult<Vec<String>> {
    c.client()
        .get("settings_list_backups", "/ca/settings/backups", &[])
}

pub(super) fn update_backup_retention(
    c: &HttpControl,
    workspace: Option<&str>,
    retention: u32,
) -> ControlResult<EffectiveSettings> {
    let body = json!({"workspace": workspace, "patch": {"backup_retention": retention}});
    c.client()
        .send("settings_update", "PATCH", "/ca/settings", &[], Some(&body))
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

pub(super) fn set_default_workspace(
    c: &HttpControl,
    workspace: Option<&str>,
) -> ControlResult<EffectiveSettings> {
    let body = json!({"workspace": workspace});
    c.client().send(
        "settings_set_default_workspace",
        "PUT",
        "/ca/settings/default-workspace",
        &[],
        Some(&body),
    )
}

pub(super) fn set_default_session(
    c: &HttpControl,
    workspace: Option<&str>,
    session: Option<&str>,
) -> ControlResult<EffectiveSettings> {
    let body = json!({"workspace": workspace, "session": session});
    c.client().send(
        "settings_set_default_session",
        "PUT",
        "/ca/settings/default-session",
        &[],
        Some(&body),
    )
}

pub(super) fn set_workspace_default_profile(
    c: &HttpControl,
    workspace: &str,
    harness: &str,
    profile: &str,
) -> ControlResult<EffectiveSettings> {
    let body = json!({"workspace": workspace, "harness": harness, "profile": profile});
    c.client().send(
        "settings_set_workspace_default_profile",
        "PUT",
        "/ca/settings/workspace-profile",
        &[],
        Some(&body),
    )
}

pub(super) fn remove_profile(c: &HttpControl, name: &str) -> ControlResult<Vec<ProfileSnapshot>> {
    let query = [("name", Some(name.to_string()))];
    c.client().send(
        "settings_remove_profile",
        "DELETE",
        "/ca/settings/profiles",
        &query,
        None,
    )
}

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
