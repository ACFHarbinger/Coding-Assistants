mod support;

use serde_json::json;
use std::path::PathBuf;
use support::FakeControl;
use tui::options::TuiOptions;

#[test]
fn test_default_options() {
    let opts = TuiOptions::default();
    assert!(opts.home.is_none());
    assert!(opts.workspace.is_none());
    assert!(opts.session.is_none());
    assert!(!opts.set_as_default_workspace_settings);
    assert!(!opts.set_as_default_session_settings);
}

#[test]
fn test_options_with_overrides() {
    let opts = TuiOptions {
        home: Some(PathBuf::from("/tmp/test_home")),
        workspace: Some(PathBuf::from("/tmp/test_workspace")),
        session: Some("test_session".to_string()),
        set_as_default_workspace_settings: true,
        set_as_default_session_settings: true,
    };

    assert_eq!(opts.home.unwrap(), PathBuf::from("/tmp/test_home"));
    assert_eq!(
        opts.workspace.unwrap(),
        PathBuf::from("/tmp/test_workspace")
    );
    assert_eq!(opts.session.unwrap(), "test_session");
    assert!(opts.set_as_default_workspace_settings);
    assert!(opts.set_as_default_session_settings);
}

#[test]
fn test_set_as_default_workspace_and_session_settings_persistence_and_audit() {
    use tempfile::tempdir;

    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let workspace_path = dir.path().join("my_workspace");
    let ws_str = workspace_path.display().to_string();

    let opts = TuiOptions {
        home: Some(home_path.clone()),
        workspace: Some(workspace_path.clone()),
        session: Some("feature_session".to_string()),
        set_as_default_workspace_settings: true,
        set_as_default_session_settings: true,
    };

    // Control persists both defaults and writes their audit rows. The answers
    // are the Python routes' (`test_settings_write_routes.py`,
    // `test_default_workspace_and_session`): `default-workspace` answers the
    // global effective settings, `default-session` the workspace's.
    let fake = FakeControl::with_empty_hub();
    let mut global = support::effective_missing_file();
    global["default_workspace"] = json!(ws_str);
    let mut effective = global.clone();
    effective["workspace"] = json!(ws_str);
    effective["default_session"] = json!("feature_session");
    effective["default_session_status"] = json!("override");
    fake.on("PUT", "/ca/settings/default-workspace", global);
    fake.on("PUT", "/ca/settings/default-session", effective.clone());
    fake.on("GET", "/ca/settings/effective", effective);
    let audit = |n: u64, field: &str, scope: &str| {
        json!({
            "id": format!("00000000-0000-4000-8000-{n:012}"), "root_path": "settings",
            "path": field, "operation": "update",
            "observed_at": format!("2026-12-11T00:00:0{n}.000000000+00:00"),
            "process_json": json!({"field": field, "scope": scope}).to_string(),
            "content_hash": null, "previous_hash": null,
            "event_hash": format!("{:064x}", n + 1), "status": "approved",
        })
    };
    fake.on(
        "GET",
        "/ca/settings/audit-events",
        json!([
            audit(0, "general.default_workspace", "global"),
            audit(1, "general.default_session", &ws_str)
        ]),
    );

    let control = fake.control();
    tui::app::persist_requested_defaults(&opts, control.as_ref()).unwrap();

    let writes = fake.writes();
    assert_eq!(writes.len(), 2);
    assert_eq!(writes[0].path, "/ca/settings/default-workspace");
    assert_eq!(writes[0].body, json!({"workspace": ws_str}));
    assert_eq!(writes[1].path, "/ca/settings/default-session");
    assert_eq!(
        writes[1].body,
        json!({"workspace": ws_str, "session": "feature_session"})
    );

    // Reload the effective settings from control.
    let effective = control.effective_settings(Some(&ws_str)).unwrap();
    assert_eq!(effective.default_workspace.as_deref().unwrap(), ws_str);
    assert_eq!(
        effective.default_session.as_deref().unwrap(),
        "feature_session"
    );

    let read_model = tui::HubReadModel::load(
        control.as_ref(),
        Some(&workspace_path),
        Some("feature_session"),
    )
    .unwrap();
    let app = tui::app::AppState::new(&opts, control.clone(), home_path, &effective, read_model);
    assert!(app.is_default_workspace_persisted);
    assert!(app.is_default_session_persisted);

    // Audit event check (control's settings audit stream, as the TUI reads it)
    let audit_events = control.list_settings_audit_events().unwrap();
    assert_eq!(audit_events.len(), 2);
    assert_eq!(audit_events[0].path, "general.default_workspace");
    assert_eq!(audit_events[1].path, "general.default_session");
    assert!(audit_events[1].process_json.contains(&ws_str));
}

#[test]
fn test_persist_defaults_reports_a_control_without_the_route() {
    // A control from before the settings routes: the router's own 404.
    let fake = FakeControl::with_empty_hub();
    let opts = TuiOptions {
        workspace: Some(PathBuf::from("/repo/x")),
        set_as_default_workspace_settings: true,
        ..TuiOptions::default()
    };
    let err = tui::app::persist_requested_defaults(&opts, fake.control().as_ref()).unwrap_err();
    assert_eq!(
        err.to_string(),
        "not available from control yet: settings_set_default_workspace"
    );

    // Today's control refuses to overwrite a settings.toml that did not load
    // (`test_an_unusable_file_is_never_overwritten`): its text is shown as is.
    let refusal = "refusing to overwrite unusable settings at /home/u/.ca/settings.toml: \
                   expected `=`";
    fake.on_status(
        "PUT",
        "/ca/settings/default-workspace",
        409,
        json!({"error": refusal}),
    );
    let err = tui::app::persist_requested_defaults(&opts, fake.control().as_ref()).unwrap_err();
    assert_eq!(err.to_string(), refusal);
}

// `ca-tui` flags, as control/src/agents/cli/command/tui_command.py `tui_argv` builds them.
#[test]
fn test_from_args_reads_every_flag_python_ca_tui_passes() {
    let opts = TuiOptions::from_args([
        "--home",
        "/tmp/h",
        "--workspace",
        "/tmp/ws",
        "--session",
        "s1",
        "--set-as-default-workspace-settings",
        "--set-as-default-session-settings",
    ])
    .unwrap()
    .unwrap();
    assert_eq!(opts.home, Some(PathBuf::from("/tmp/h")));
    assert_eq!(opts.workspace, Some(PathBuf::from("/tmp/ws")));
    assert_eq!(opts.session.as_deref(), Some("s1"));
    assert!(opts.set_as_default_workspace_settings);
    assert!(opts.set_as_default_session_settings);

    let inline = TuiOptions::from_args(["--workspace=/tmp/a=b"])
        .unwrap()
        .unwrap();
    assert_eq!(inline.workspace, Some(PathBuf::from("/tmp/a=b")));
    assert!(TuiOptions::from_args(Vec::<String>::new())
        .unwrap()
        .unwrap()
        .home
        .is_none());
}

#[test]
fn test_from_args_help_and_errors() {
    assert!(TuiOptions::from_args(["--help"]).unwrap().is_none());
    assert_eq!(
        TuiOptions::from_args(["--session"]).unwrap_err(),
        "--session needs a value"
    );
    assert_eq!(
        TuiOptions::from_args(["--bogus"]).unwrap_err(),
        "unexpected argument '--bogus'"
    );
    assert!(TuiOptions::from_args(["--set-as-default-session-settings=1"]).is_err());
}
