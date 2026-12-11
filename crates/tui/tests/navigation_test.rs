mod support;

use serde_json::json;
use support::FakeControl;
use tempfile::tempdir;
use tui::app::{AppState, TabIndex};
use tui::control::{EffectiveSettings, TuiPatch};
use tui::{HubReadModel, TuiOptions};

#[test]
fn test_tui_app_state_navigation_and_command_palette() {
    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let fake = FakeControl::with_empty_hub();
    let control = fake.control();
    let effective = control.effective_settings(None).unwrap();

    let opts = TuiOptions::default();
    let read_model = HubReadModel::empty(effective.clone());

    let mut app = AppState::new(&opts, control, home_path, &effective, read_model);

    // Default tab is Orchestrate
    assert_eq!(app.active_tab, TabIndex::Orchestrate);

    // Tab cycle navigation
    app.active_tab = app.active_tab.next();
    assert_eq!(app.active_tab, TabIndex::ChatAndMemory);

    app.active_tab = app.active_tab.next();
    assert_eq!(app.active_tab, TabIndex::SharedHub);

    app.active_tab = app.active_tab.next();
    assert_eq!(app.active_tab, TabIndex::Settings);

    app.active_tab = app.active_tab.next();
    assert_eq!(app.active_tab, TabIndex::HarnessPanes);

    app.active_tab = app.active_tab.next();
    assert_eq!(app.active_tab, TabIndex::Orchestrate);

    // Command palette execution
    app.command_input = String::from("chat");
    app.execute_command();
    assert_eq!(app.active_tab, TabIndex::ChatAndMemory);

    app.command_input = String::from("panes");
    app.execute_command();
    assert_eq!(app.active_tab, TabIndex::HarnessPanes);

    app.command_input = String::from("settings");
    app.execute_command();
    assert_eq!(app.active_tab, TabIndex::Settings);

    app.command_input = String::from("help");
    app.execute_command();
    assert!(app.is_help_open);

    app.command_input = String::from("quit");
    app.execute_command();
    assert!(app.should_quit);
}

#[test]
fn test_refresh_hides_internal_hub_errors() {
    let dir = tempdir().unwrap();
    let fake = FakeControl::with_empty_hub();
    fake.on_status(
        "GET",
        "/ca/sessions",
        500,
        json!({"error": "io: Not a directory (os error 20)"}),
    );
    let effective = EffectiveSettings::default();
    let read_model = HubReadModel::empty(effective.clone());

    let mut app = AppState::new(
        &TuiOptions::default(),
        fake.control(),
        dir.path().to_path_buf(),
        &effective,
        read_model,
    );
    app.refresh();

    assert_eq!(
        app.status_message,
        "Hub data is temporarily unavailable; press r to retry."
    );
}

#[test]
fn test_tui_preferences_and_prefix_mode() {
    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let fake = FakeControl::with_empty_hub();
    let control = fake.control();
    let effective = control.effective_settings(None).unwrap();

    assert_eq!(effective.tui.prefix_chord, "ctrl+b");
    assert!(!effective.tui.unicode_fallback);
    assert!(effective.tui.bell_notification);
    assert!(effective.tui.high_contrast);

    let opts = TuiOptions::default();
    let read_model = HubReadModel::empty(effective.clone());

    let mut app = AppState::new(&opts, control.clone(), home_path, &effective, read_model);
    assert!(!app.is_prefix_mode_active);
    app.is_prefix_mode_active = true;
    assert!(app.is_prefix_mode_active);

    // Control applies the patch and answers the new effective settings.
    let mut updated = support::effective_missing_file();
    updated["tui"] = json!({
        "prefix_chord": "ctrl+a", "unicode_fallback": true,
        "bell_notification": false, "high_contrast": true,
    });
    fake.on("PATCH", "/ca/settings/tui", updated.clone());
    let patch = TuiPatch {
        prefix_chord: Some("ctrl+a".into()),
        unicode_fallback: Some(true),
        bell_notification: Some(false),
        high_contrast: None,
    };
    control.update_tui_settings(&patch).unwrap();
    assert_eq!(
        fake.last("PATCH", "/ca/settings/tui").unwrap().body,
        json!({"prefix_chord": "ctrl+a", "unicode_fallback": true, "bell_notification": false})
    );

    fake.on("GET", "/ca/settings/effective", updated);
    let reloaded = control.effective_settings(None).unwrap();
    assert_eq!(reloaded.tui.prefix_chord, "ctrl+a");
    assert!(reloaded.tui.unicode_fallback);
    assert!(!reloaded.tui.bell_notification);
}

#[test]
fn test_default_effective_settings_match_controls_missing_file_answer() {
    let golden: EffectiveSettings =
        serde_json::from_value(support::effective_missing_file()).unwrap();
    assert_eq!(EffectiveSettings::default(), golden);
}
