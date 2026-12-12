//! Start-up without a terminal: `prepare_app` resolves the data dir, workspace
//! and session from control and takes the first read.

mod support;

use serde_json::json;
use std::path::PathBuf;
use support::FakeControl;
use tui::app::prepare_app;
use tui::TuiOptions;

#[test]
fn prepare_app_uses_controls_defaults_and_data_dir() {
    let fake = FakeControl::with_empty_hub();
    let dir = tempfile::tempdir().unwrap();
    let data_dir = dir.path().display().to_string();
    fake.on("GET", "/ca/agents/data-dir", json!(data_dir));
    let mut effective = support::effective_missing_file();
    effective["default_workspace"] = json!("/repo/default");
    effective["default_session"] = json!("sess-1");
    fake.on("GET", "/ca/settings/effective", effective);

    let (app, failed) = prepare_app(&TuiOptions::default(), fake.control());
    assert!(!failed);
    assert_eq!(app.home_dir, PathBuf::from(&data_dir));
    assert_eq!(app.workspace_path, Some(PathBuf::from("/repo/default")));
    assert_eq!(app.session_id.as_deref(), Some("sess-1"));
    let channel = fake.last("GET", "/ca/channels/messages").unwrap();
    assert_eq!(channel.q("channel"), Some("session:sess-1"));
    assert!(fake.writes().is_empty());
}

#[test]
fn prepare_app_starts_empty_when_the_first_read_fails() {
    let fake = FakeControl::with_empty_hub();
    fake.on_status(
        "GET",
        "/ca/tasks",
        500,
        json!({"error": "sqlite: disk I/O error"}),
    );
    let dir = tempfile::tempdir().unwrap();
    let options = TuiOptions {
        home: Some(dir.path().to_path_buf()),
        session: Some("given".into()),
        ..TuiOptions::default()
    };

    let (app, failed) = prepare_app(&options, fake.control());
    assert!(failed);
    assert_eq!(app.home_dir, dir.path());
    assert_eq!(app.session_id.as_deref(), Some("given"));
    assert!(app.read_model.work_sessions.is_empty());
    assert_eq!(
        app.status_message,
        "Hub data is temporarily unavailable; press r to retry."
    );
    // `--home` was given, so the data dir was not asked for.
    assert!(fake.last("GET", "/ca/agents/data-dir").is_none());
}
