//! Integration tests for TUI T5: Danger zone, Memory search, Audit journal, and
//! Budgets (#139), against a scripted CA control.

mod support;

use serde_json::{json, Value};
use std::fs;
use std::path::PathBuf;
use support::{golden_named, golden_output, FakeControl};
use tempfile::tempdir;
use tui::app::danger_ops::{DangerAction, DangerButton};
use tui::app::state::{AppState, TabIndex};
use tui::app::views::HubViewMode;

fn setup_test_env() -> (tempfile::TempDir, PathBuf, FakeControl, AppState) {
    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let fake = FakeControl::with_empty_hub();
    let app = support::new_app(&fake, home_path.clone());
    (dir, home_path, fake, app)
}

#[test]
fn test_danger_zone_cancel_first_and_exact_target_match() {
    let (dir, _home_path, fake, mut app) = setup_test_env();
    let ws_path = dir.path().join("my-workspace");
    fs::create_dir_all(&ws_path).unwrap();
    app.workspace_path = Some(ws_path.clone());
    let ws_str = ws_path.display().to_string();
    let control = app.control.clone();

    // 1. Cancel-first focus contract
    app.danger
        .open(DangerAction::ResetWorkspaceOverrides, "my-workspace".into());
    assert!(app.danger.is_open);
    assert_eq!(app.danger.focused_button, DangerButton::Cancel);
    assert!(!app.danger.is_matched());

    // Toggle button to Confirm
    app.danger.toggle_button();
    assert_eq!(app.danger.focused_button, DangerButton::Confirm);

    // Mismatch rejects
    app.danger.input_text = "wrong-workspace".into();
    assert!(!app.danger.is_matched());
    let err = app.danger.execute(control.as_ref(), Some(&ws_path));
    assert!(err.is_err());
    assert!(err
        .unwrap_err()
        .to_string()
        .contains("Type \"my-workspace\" exactly to confirm"));

    // Close
    app.danger.close();
    assert!(!app.danger.is_open);
    assert!(fake.writes().is_empty());

    // 2. ResetWorkspaceOverrides (recoverable): one control call (proposed route)
    let mut reset = support::effective_missing_file();
    reset["workspace"] = json!(ws_str);
    fake.on("POST", "/ca/settings/danger/reset-workspace", reset);
    app.danger
        .open(DangerAction::ResetWorkspaceOverrides, "my-workspace".into());
    app.danger.input_text = "my-workspace".into();
    app.danger.focused_button = DangerButton::Confirm;
    let msg = app
        .danger
        .execute(control.as_ref(), Some(&ws_path))
        .unwrap();
    assert!(msg.contains("reset to global defaults"));
    assert_eq!(
        fake.last("POST", "/ca/settings/danger/reset-workspace")
            .unwrap()
            .body,
        json!({"workspace": ws_str})
    );

    // 3. PurgeTranscript (irreversible): control answers the deleted row count
    fake.on("POST", "/ca/settings/danger/purge-transcript", json!(1));
    app.danger
        .open(DangerAction::PurgeTranscript, "my-workspace".into());
    app.danger.input_text = "my-workspace".into();
    app.danger.focused_button = DangerButton::Confirm;
    let msg = app
        .danger
        .execute(control.as_ref(), Some(&ws_path))
        .unwrap();
    assert!(msg.contains("Purged 1 transcript message(s)"));
    assert_eq!(
        fake.last("POST", "/ca/settings/danger/purge-transcript")
            .unwrap()
            .body,
        json!({"workspace": ws_str})
    );

    // 4. PurgeMemories (irreversible)
    fake.on("POST", "/ca/settings/danger/purge-memories", json!(1));
    app.danger
        .open(DangerAction::PurgeMemories, "my-workspace".into());
    app.danger.input_text = "my-workspace".into();
    app.danger.focused_button = DangerButton::Confirm;
    let msg = app
        .danger
        .execute(control.as_ref(), Some(&ws_path))
        .unwrap();
    assert!(msg.contains("Purged 1 memory item(s)"));
    assert_eq!(
        fake.last("POST", "/ca/settings/danger/purge-memories")
            .unwrap()
            .body,
        json!({"workspace": ws_str})
    );

    // 5. PurgeAllData (irreversible): `{messages, memories}`
    fake.on(
        "POST",
        "/ca/settings/danger/purge-workspace",
        json!({"messages": 1, "memories": 1}),
    );
    app.danger
        .open(DangerAction::PurgeAllData, "my-workspace".into());
    app.danger.input_text = "my-workspace".into();
    app.danger.focused_button = DangerButton::Confirm;
    let msg = app
        .danger
        .execute(control.as_ref(), Some(&ws_path))
        .unwrap();
    assert!(msg.contains("Purged 1 transcript message(s) and 1 memory item(s)"));

    // 6. DeleteProfile (irreversible): `DELETE /ca/settings/profiles?name=`
    // answers the profiles left.
    fake.on("DELETE", "/ca/settings/profiles", json!([]));
    app.danger.open(
        DangerAction::DeleteProfile("doomed-profile".into()),
        "doomed-profile".into(),
    );
    app.danger.input_text = "doomed-profile".into();
    app.danger.focused_button = DangerButton::Confirm;
    let msg = app
        .danger
        .execute(control.as_ref(), Some(&ws_path))
        .unwrap();
    assert!(msg.contains("permanently deleted"));
    let delete = fake.last("DELETE", "/ca/settings/profiles").unwrap();
    assert_eq!(delete.q("name"), Some("doomed-profile"));

    // A refused purge keeps the dialog open and shows control's reason.
    fake.on_status(
        "POST",
        "/ca/settings/danger/purge-transcript",
        403,
        json!({"error": "overseer role required"}),
    );
    app.danger
        .open(DangerAction::PurgeTranscript, "my-workspace".into());
    app.danger.input_text = "my-workspace".into();
    let err = app
        .danger
        .execute(control.as_ref(), Some(&ws_path))
        .unwrap_err();
    assert_eq!(err.to_string(), "overseer role required");
    assert!(app.danger.is_open);
}

#[test]
fn test_memory_search_and_scope_filtering() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();
    let mut global = golden_output("store_memory/hub_list_memories.json", 0)[1].clone();
    global["title"] = json!("Global Convention");
    global["body"] = json!("All Rust code must be <= 500 LoC per file.");
    let mut local = golden_output("store_memory/hub_list_memories.json", 0)[0].clone();
    local["title"] = json!("Workspace Build Instructions");
    local["workspace_path"] = json!("/repo/assistants");
    let (all, scoped) = (json!([global.clone(), local.clone()]), json!([local]));
    fake.on_fn("GET", "/ca/memory", move |req| {
        assert_eq!(req.q("include_stale"), Some("true"));
        match (req.q("scope"), req.q("workspace")) {
            (Some("workspace"), Some("/repo/assistants")) => (200, scoped.clone()),
            (None, None) => (200, all.clone()),
            other => panic!("unexpected memory query {other:?}"),
        }
    });
    let hit = json!([global]);
    fake.on_fn("GET", "/ca/memory/search", move |req| {
        assert_eq!(req.q("query"), Some("500 LoC"));
        (200, hit.clone())
    });
    let control = app.control.clone();

    // 1. Empty query returns all memories
    app.memory.query.clear();
    let count = app.memory.execute_search(control.as_ref(), None).unwrap();
    assert_eq!(count, 2);

    // 2. Query search
    app.memory.query = "500 LoC".into();
    let count = app.memory.execute_search(control.as_ref(), None).unwrap();
    assert_eq!(count, 1);
    assert_eq!(
        app.memory.results[0].title.as_deref(),
        Some("Global Convention")
    );

    // 3. Scope filtering
    app.memory.query.clear();
    app.memory.scope_filter = Some("workspace".into());
    let count = app
        .memory
        .execute_search(control.as_ref(), Some(&PathBuf::from("/repo/assistants")))
        .unwrap();
    assert_eq!(count, 1);
    assert_eq!(
        app.memory.results[0].title.as_deref(),
        Some("Workspace Build Instructions")
    );

    // Cycle scope
    app.memory.cycle_scope();
    assert_eq!(app.memory.scope_filter, None);
}

#[test]
fn test_audit_journal_review_and_hash_chain() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();

    // The recorded audit chain (fixtures/golden/audit/shape.json).
    let events = golden_named("audit/shape.json", "events");
    fake.on_fn("GET", "/ca/audit", move |req| {
        assert_eq!(req.q("pending_only"), Some("false"));
        (200, events.clone())
    });

    app.refresh();
    assert_eq!(app.read_model.all_audit_events.len(), 10);

    let events = &app.read_model.all_audit_events;
    let mut chain_valid = true;
    for i in 1..events.len() {
        if events[i].previous_hash.as_deref() != Some(events[i - 1].event_hash.as_str()) {
            chain_valid = false;
            break;
        }
    }
    assert!(chain_valid, "Hash chain should be continuous and valid");

    // Test command palette navigation to audit and budgets
    app.command_input = "audit".into();
    app.execute_command();
    assert_eq!(app.active_tab, TabIndex::SharedHub);
    assert_eq!(app.hub_view_mode, HubViewMode::AuditJournal);

    app.command_input = "budgets".into();
    app.execute_command();
    assert_eq!(app.active_tab, TabIndex::SharedHub);
    assert_eq!(app.hub_view_mode, HubViewMode::Budgets);
}

#[test]
fn test_truthful_budgets_and_metrics() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();

    // Budgets come from `GET /ca/settings/agent-budgets` (Tauri
    // `settings_list_agent_budgets`); metrics from `GET /ca/metrics`.
    let mut row = golden_output("store_work/settings_list_agent_budgets.json", 1)[0].clone();
    row["agent_id"] = json!("gemini");
    row["limit_units"] = json!(1000.0);
    fake.on("GET", "/ca/settings/agent-budgets", Value::Array(vec![row]));
    fake.on(
        "GET",
        "/ca/metrics",
        golden_output("store_work/hub_list_agent_metrics.json", 1),
    );

    app.refresh();
    assert_eq!(app.read_model.agent_budgets.len(), 1);
    let b = &app.read_model.agent_budgets[0];
    assert_eq!(b.agent_id, "gemini");
    assert_eq!(b.limit_units, 1000.0);
    assert!(!b.paused);
    assert_eq!(app.read_model.agent_metrics.len(), 1);
    assert_eq!(app.read_model.agent_metrics[0].tokens_used, 1050);
}
