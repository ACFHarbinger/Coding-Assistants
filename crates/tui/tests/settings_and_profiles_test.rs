//! Integration tests for TUI T5: Settings mutations, profiles, and recovery
//! (#139), against a scripted CA control. Control owns `settings.toml` and
//! writes the settings audit rows, so these tests check what the TUI asks for.

mod support;

use serde_json::{json, Value};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use support::{golden_cases, FakeControl};
use tempfile::tempdir;
use tui::app::settings_ops::{format_field_status, SettingsScope, SettingsSection};
use tui::app::state::{AppState, TabIndex};
use tui::control::{FieldStatus, LoadStatus};

fn setup_test_env() -> (tempfile::TempDir, PathBuf, FakeControl, AppState) {
    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let fake = FakeControl::with_empty_hub();
    let app = support::new_app(&fake, home_path.clone());
    (dir, home_path, fake, app)
}

/// Serve `effective` from GET and apply PATCH `/ca/settings/tui` (a proposed
/// route control does not serve yet) and `/ca/settings` to it.
fn script_settings(fake: &FakeControl) -> Arc<Mutex<Value>> {
    let state = Arc::new(Mutex::new(support::effective_missing_file()));
    let read = state.clone();
    fake.on_fn("GET", "/ca/settings/effective", move |_| {
        (200, read.lock().unwrap().clone())
    });
    let tui = state.clone();
    fake.on_fn("PATCH", "/ca/settings/tui", move |req| {
        let mut eff = tui.lock().unwrap();
        for (k, v) in req.body.as_object().unwrap() {
            eff["tui"][k] = v.clone();
        }
        (200, eff.clone())
    });
    let retention = state.clone();
    fake.on_fn("PATCH", "/ca/settings", move |req| {
        let mut eff = retention.lock().unwrap();
        eff["backup_retention"] = req.body["patch"]["backup_retention"].clone();
        (200, eff.clone())
    });
    state
}

#[test]
fn test_settings_navigation_and_typed_mutations() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();
    let settings = script_settings(&fake);
    let control = app.control.clone();

    // 1. Navigate to Settings
    app.active_tab = TabIndex::Settings;
    assert_eq!(app.settings.active_section, SettingsSection::General);
    assert_eq!(app.settings.active_scope, SettingsScope::Global);

    // 2. Cycle sections
    app.settings.next_section();
    assert_eq!(app.settings.active_section, SettingsSection::TuiPreferences);
    app.settings.next_section();
    assert_eq!(app.settings.active_section, SettingsSection::Profiles);
    app.settings.next_section();
    assert_eq!(app.settings.active_section, SettingsSection::Advanced);
    app.settings.next_section();
    assert_eq!(app.settings.active_section, SettingsSection::DangerZone);
    app.settings.prev_section();
    assert_eq!(app.settings.active_section, SettingsSection::Advanced);

    // 3. Scope toggle
    app.settings.toggle_scope();
    assert_eq!(app.settings.active_scope, SettingsScope::Workspace);
    assert_eq!(app.settings.active_scope.badge(), "[Workspace]");
    app.settings.toggle_scope();
    assert_eq!(app.settings.active_scope, SettingsScope::Global);
    assert_eq!(app.settings.active_scope.badge(), "[Global]");

    // 4. Inheritance formatting
    assert_eq!(
        format_field_status(FieldStatus::Inherited),
        "[Inherited: Global]"
    );
    assert_eq!(
        format_field_status(FieldStatus::Override),
        "[Overridden: Workspace]"
    );

    // 5. Typed mutations (control writes the audit rows; the `[tui]` toggles use
    // the proposed `PATCH /ca/settings/tui`, backup retention `PATCH /ca/settings`)
    let new_bell = app.settings.toggle_bell(control.as_ref()).unwrap();
    let eff = control.effective_settings(None).unwrap();
    assert_eq!(eff.tui.bell_notification, new_bell);
    assert!(!new_bell, "the default (true) was flipped");

    let new_unicode = app.settings.toggle_unicode(control.as_ref()).unwrap();
    let eff = control.effective_settings(None).unwrap();
    assert_eq!(eff.tui.unicode_fallback, new_unicode);

    let new_chord = app.settings.cycle_prefix(control.as_ref()).unwrap();
    let eff = control.effective_settings(None).unwrap();
    assert_eq!(eff.tui.prefix_chord, new_chord);
    assert_eq!(new_chord, "ctrl+a");

    app.settings
        .set_backup_retention(control.as_ref(), 7)
        .unwrap();
    let eff = control.effective_settings(None).unwrap();
    assert_eq!(eff.backup_retention, 7);
    assert_eq!(settings.lock().unwrap()["backup_retention"], json!(7));

    // Verify what was asked of control (one field per call, as the audit expects)
    let writes: Vec<(String, String, Value)> = fake
        .writes()
        .into_iter()
        .map(|r| (r.method, r.path, r.body))
        .collect();
    assert_eq!(
        writes,
        vec![
            (
                "PATCH".into(),
                "/ca/settings/tui".into(),
                json!({"bell_notification": false})
            ),
            (
                "PATCH".into(),
                "/ca/settings/tui".into(),
                json!({"unicode_fallback": true})
            ),
            (
                "PATCH".into(),
                "/ca/settings/tui".into(),
                json!({"prefix_chord": "ctrl+a"})
            ),
            (
                "PATCH".into(),
                "/ca/settings".into(),
                json!({"workspace": null, "patch": {"backup_retention": 7}})
            ),
        ]
    );
}

/// `GET /ca/settings/profiles` with one env-var profile, in the route's key order.
fn app_profiles_json() -> Value {
    json!([{
        "name": "gemini-pro", "provider": "gemini", "model": "gemini-2.5-pro",
        "base_url": null, "secret_source": "env_var",
        "secret_badge": "Env Var $GEMINI_API_KEY",
    }])
}

#[test]
fn test_provider_profiles_select_only_and_source_badges() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();
    let control = app.control.clone();

    // A global profile as control lists it.
    fake.on("GET", "/ca/settings/profiles", app_profiles_json());

    app.refresh();
    assert_eq!(app.read_model.profiles.len(), 1);
    let prof = &app.read_model.profiles[0];
    assert_eq!(prof.name, "gemini-pro");
    assert_eq!(prof.provider, "gemini");
    assert_eq!(prof.secret_badge, "Env Var $GEMINI_API_KEY");

    // Select profile for workspace (select-only). A harness row as
    // `PUT /ca/settings/workspace-default-profile` answers it.
    let mut updated = support::effective_missing_file();
    updated["workspace"] = json!("/repo/project");
    updated["profiles"] = app_profiles_json();
    updated["harnesses"] = json!([{
        "harness": "gemini", "executable": "gemini", "workdir": null,
        "capture_polling": true, "inject_permission": true,
        "default_profile": "gemini-pro", "default_profile_status": "override",
        "default_profile_badge": "Env Var $GEMINI_API_KEY",
        "selected_model": "gemini-2.5-pro", "selected_model_status": "inherited",
        "selected_effort": null, "selected_effort_status": "inherited",
        "selected_kimi_mode": null, "selected_kimi_mode_status": "inherited",
    }]);
    fake.on(
        "PUT",
        "/ca/settings/workspace-default-profile",
        updated.clone(),
    );
    fake.on("GET", "/ca/settings/effective", updated);
    app.settings
        .select_workspace_profile(control.as_ref(), "/repo/project", "gemini", "gemini-pro")
        .unwrap();
    assert_eq!(
        fake.last("PUT", "/ca/settings/workspace-default-profile")
            .unwrap()
            .body,
        json!({"workspace": "/repo/project", "harness": "gemini", "profile": "gemini-pro"})
    );

    let updated_eff = control.effective_settings(Some("/repo/project")).unwrap();
    let harness_override = updated_eff
        .harnesses
        .iter()
        .find(|h| h.harness == "gemini")
        .unwrap();
    assert_eq!(harness_override.default_profile, Some("gemini-pro".into()));
    assert_eq!(
        harness_override.default_profile_status,
        FieldStatus::Override
    );
}

#[test]
fn test_malformed_settings_resilience_and_backup_recovery() {
    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let fake = FakeControl::with_empty_hub();

    // 1-2. Control reports an unusable settings.toml (golden load error) and two backups.
    let broken = golden_cases("keyring_settings/load-errors.json")[1]["load"].clone();
    let status = Arc::new(Mutex::new(broken.clone()));
    let read = status.clone();
    fake.on_fn("GET", "/ca/settings/load-status", move |_| {
        (200, read.lock().unwrap().clone())
    });
    fake.on(
        "GET",
        "/ca/settings/backups",
        json!([
            "settings-20261211T000002000Z.toml",
            "settings-20261211T000001000Z.toml"
        ]),
    );
    let fixed = status.clone();
    fake.on_fn("POST", "/ca/settings/backups/restore", move |req| {
        *fixed.lock().unwrap() = json!({"status": "loaded"});
        (200, req.body["name"].clone())
    });
    let reset = status.clone();
    fake.on_fn("POST", "/ca/settings/quarantine", move |_| {
        *reset.lock().unwrap() = json!({"status": "loaded"});
        (200, json!("settings.toml.invalid.20261211T000003Z"))
    });
    let control = fake.control();

    // 3. Load HubReadModel and AppState: must not panic, starts safely on defaults
    let read_model = tui::HubReadModel::load(control.as_ref(), None, None).unwrap();
    match &read_model.settings_load.status {
        LoadStatus::Invalid { reason } => {
            assert!(!reason.is_empty());
        }
        LoadStatus::Unreadable { reason } => {
            assert!(!reason.is_empty());
        }
        _ => panic!("Expected load status to be Invalid or Unreadable"),
    }

    let effective = control.effective_settings(None).unwrap();
    let mut app = AppState::new(
        &tui::TuiOptions::default(),
        control.clone(),
        home_path,
        &effective,
        read_model,
    );

    // Recovery modal automatically opens to assist user
    assert!(app.recovery.is_open);
    assert!(!app.read_model.backups.is_empty());

    // 4. Restore selected backup
    let restored = app
        .recovery
        .restore_selected(control.as_ref(), &app.read_model.backups)
        .unwrap();
    assert_eq!(restored, "settings-20261211T000002000Z.toml");
    assert!(!app.recovery.is_open);
    assert_eq!(
        fake.last("POST", "/ca/settings/backups/restore")
            .unwrap()
            .body,
        json!({"name": "settings-20261211T000002000Z.toml"})
    );

    // Settings are restored and valid again
    assert_eq!(control.settings_load_status().unwrap(), LoadStatus::Loaded);

    // 5. Test quarantine and reset
    *status.lock().unwrap() = broken;
    let corrupt_model = tui::HubReadModel::load(control.as_ref(), None, None).unwrap();
    app.recovery
        .check_load_status(&corrupt_model.settings_load.status);
    assert!(app.recovery.is_open);

    let quarantined = app.recovery.quarantine_and_reset(control.as_ref()).unwrap();
    assert!(quarantined.starts_with("settings.toml.invalid"));
    assert!(fake.last("POST", "/ca/settings/quarantine").is_some());
    assert_eq!(control.settings_load_status().unwrap(), LoadStatus::Loaded);
}

#[test]
fn test_settings_writes_say_when_control_lacks_the_route() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();
    let control = app.control.clone();
    let err = app.settings.toggle_bell(control.as_ref()).unwrap_err();
    assert_eq!(
        err.to_string(),
        "not available from control yet: settings_update_tui"
    );
    let err = app
        .recovery
        .quarantine_and_reset(control.as_ref())
        .unwrap_err();
    assert_eq!(
        err.to_string(),
        "not available from control yet: settings_quarantine"
    );
    assert!(fake.last("PATCH", "/ca/settings/tui").is_some());
}
