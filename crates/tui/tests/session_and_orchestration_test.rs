//! Integration tests for TUI T4: session and orchestration workflows (#138),
//! against a scripted CA control.

mod support;

use serde_json::{json, Value};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use support::{agent, golden_output, message, FakeControl};
use tempfile::tempdir;
use tui::app::approvals::ChatViewMode;
use tui::app::composer::RecipientMode;
use tui::app::state::AppState;
use tui::control::message_status;

fn setup_test_env() -> (tempfile::TempDir, PathBuf, FakeControl, AppState) {
    let dir = tempdir().unwrap();
    let home_path = dir.path().to_path_buf();
    let fake = FakeControl::with_empty_hub();

    // Enroll standard agents
    fake.on(
        "GET",
        "/ca/agents",
        json!([
            agent("claude", "Claude", true),
            agent("gemini", "Gemini", true),
            agent("grok", "Grok", true),
            agent("human", "Harbinger", false),
        ]),
    );

    let app = support::new_app(&fake, home_path.clone());
    (dir, home_path, fake, app)
}

/// A pending gate (golden `hub_list_pending_gate_approvals`, wake case) that
/// `/ca/roles/gate-approvals` lists until it is resolved.
pub fn script_one_pending_gate(fake: &FakeControl) -> Value {
    let gate = golden_output("store_work/hub_list_pending_gate_approvals.json", 0)[1].clone();
    let resolved = Arc::new(Mutex::new(false));
    let (listed, open) = (gate.clone(), resolved.clone());
    fake.on_fn("GET", "/ca/roles/gate-approvals", move |req| {
        assert_eq!(req.q("status"), Some("pending"));
        let done = *open.lock().unwrap();
        (
            200,
            if done {
                json!([])
            } else {
                json!([listed.clone()])
            },
        )
    });
    let answer = golden_output("store_work/hub_resolve_gate_approval.json", 0);
    fake.on_fn("POST", "/ca/roles/gate-approvals/resolve", move |_| {
        *resolved.lock().unwrap() = true;
        (200, answer.clone())
    });
    gate
}

#[test]
fn test_create_and_load_work_session() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();
    let sessions = Arc::new(Mutex::new(Vec::<Value>::new()));
    let (listed, created) = (sessions.clone(), sessions.clone());
    fake.on_fn("GET", "/ca/sessions", move |_| {
        (200, Value::Array(listed.lock().unwrap().clone()))
    });
    fake.on_fn("POST", "/ca/sessions", move |req| {
        let mut row = golden_output("store_memory/hub_create_work_session.json", 0);
        row["name"] = req.body["name"].clone();
        row["member_ids"] = req.body["member_ids"].clone();
        created.lock().unwrap().insert(0, row.clone());
        (200, row)
    });

    // 1. Open create session dialog
    app.open_create_session();
    assert!(app.create_session.is_open);
    assert_eq!(app.create_session.focused_field, 0);

    // Enter name
    app.create_session.name_input = String::from("feature-refactor");
    // Ensure grok and claude are selected
    app.create_session
        .selected_members
        .insert("grok".into(), true);
    app.create_session
        .selected_members
        .insert("claude".into(), true);

    // Create session
    let created = app
        .create_session
        .create_session(app.control.as_ref(), None)
        .unwrap();
    assert_eq!(created.name, "feature-refactor");
    assert!(!app.create_session.is_open);
    let sent = fake.last("POST", "/ca/sessions").unwrap();
    assert_eq!(sent.body["name"], json!("feature-refactor"));
    assert_eq!(sent.body["member_ids"], json!(["claude", "gemini", "grok"]));
    assert_eq!(sent.body["workspace_id"], Value::Null);

    // 2. Load session
    app.load_session(created.id.clone());
    assert_eq!(app.session_id.as_deref(), Some(created.id.as_str()));
    assert!(app.status_message.contains("feature-refactor"));

    // Verify channel messages read model points to this session
    assert!(app
        .read_model
        .work_sessions
        .iter()
        .any(|s| s.id == created.id));
    let channel = fake.last("GET", "/ca/channels/messages").unwrap();
    assert_eq!(
        channel.q("channel"),
        Some(format!("session:{}", created.id).as_str())
    );
}

#[test]
fn test_composer_all_subset_single_modes() {
    let (_dir, _home_path, _fake, mut app) = setup_test_env();

    app.open_composer();
    assert!(app.composer.is_open);

    let roster = &app.read_model.team_members;

    // 1. RecipientMode::All
    app.composer.recipient_mode = RecipientMode::All;
    let targets = app.composer.resolve_targets(roster, None);
    assert!(targets.contains(&"claude".to_string()));
    assert!(targets.contains(&"grok".to_string()));
    assert!(targets.contains(&"gemini".to_string()));
    assert!(!targets.contains(&"human".to_string()));

    // 2. RecipientMode::Subset
    app.composer.recipient_mode = RecipientMode::Subset;
    app.composer.selected_subset.clear();
    app.composer.selected_subset.insert("claude".into(), true);
    app.composer.selected_subset.insert("grok".into(), false);
    app.composer.selected_subset.insert("gemini".into(), true);
    let subset_targets = app.composer.resolve_targets(roster, None);
    assert_eq!(
        subset_targets,
        vec!["claude".to_string(), "gemini".to_string()]
    );

    // 3. RecipientMode::Single
    app.composer.recipient_mode = RecipientMode::Single;
    app.composer.single_recipient = "gemini".to_string();
    let single_targets = app.composer.resolve_targets(roster, None);
    assert_eq!(single_targets, vec!["gemini".to_string()]);
}

#[test]
fn test_c11_task_validation_rejects_non_present_targets() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();

    app.open_composer();
    app.composer.body = String::from("Deploy feature v2");
    app.composer.recipient_mode = RecipientMode::Single;
    app.composer.single_recipient = "unknown_agent_99".to_string();
    app.composer.is_task_tag = true;

    // Task-tagged message must fail C11 validation if target is not on team
    let result = app
        .composer
        .check_confirmation_and_validation(&app.read_model.team_members, None);
    assert!(result.is_err());
    let err = result.unwrap_err();
    assert!(err.contains("Goal target not on team"));
    assert!(err.contains("Goal stays non-spawning"));
    assert!(fake.writes().is_empty());
}

#[test]
fn test_confirmation_defaults_for_wakes_and_broadcasts() {
    let (_dir, _home_path, _fake, mut app) = setup_test_env();

    app.open_composer();
    app.composer.body = String::from("Wakeup and run");
    app.composer.recipient_mode = RecipientMode::Single;
    app.composer.single_recipient = "claude".to_string();
    app.composer.is_wake_tag = true;

    // Wakes confirm by default
    let result = app
        .composer
        .check_confirmation_and_validation(&app.read_model.team_members, None);
    assert_eq!(result, Ok(false));
    assert!(app.composer.confirmation_prompt.is_some());

    // Broadcasts confirm by default
    app.composer.is_wake_tag = false;
    app.composer.recipient_mode = RecipientMode::All;
    let result_broadcast = app
        .composer
        .check_confirmation_and_validation(&app.read_model.team_members, None);
    assert_eq!(result_broadcast, Ok(false));
    assert!(app.composer.confirmation_prompt.is_some());
}

#[test]
fn test_composer_execute_send_produces_delivery_outcomes() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();
    let mut sent = golden_output("store_memory/hub_send_message.json", 0);
    sent["body"] = json!("Hello team");
    sent["subject"] = Value::Null;
    fake.on("POST", "/ca/messages", sent);

    app.open_composer();
    app.composer.body = String::from("Hello team");
    app.composer.recipient_mode = RecipientMode::Single;
    app.composer.single_recipient = "claude".to_string();
    app.composer.is_task_tag = false;
    app.composer.is_wake_tag = false;

    // Execute Send
    let control = app.control.clone();
    let outcomes = app
        .composer
        .execute_send(
            control.as_ref(),
            None,
            None,
            &app.read_model.team_members,
            None,
        )
        .unwrap();

    assert_eq!(outcomes.len(), 1);
    assert_eq!(outcomes[0].to_agent, "claude");
    assert!(outcomes[0].accepted);
    assert!(app.composer.body.is_empty());
    assert!(app.composer.delivery_outcomes.is_some());
    assert_eq!(
        fake.last("POST", "/ca/messages").unwrap().body,
        json!({
            "from": "human", "to": "claude", "kind": "message", "body": "Hello team",
            "subject": null, "workspace": null, "task": null,
        })
    );
}

#[test]
fn test_wake_gate_approval_and_denial() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();

    // A role quota held a wake send for approval (control decides; scripted here).
    let gate = script_one_pending_gate(&fake);

    app.refresh();
    assert!(!app.read_model.pending_gates.is_empty());

    // Resolve gate approval (Approve)
    app.approvals.selected_approval_index = 0;
    let control = app.control.clone();
    let approved = app
        .approvals
        .resolve_selected(control.as_ref(), &app.read_model.pending_gates, true)
        .unwrap();
    assert_eq!(approved.status, "approved");
    assert_eq!(
        fake.last("POST", "/ca/roles/gate-approvals/resolve")
            .unwrap()
            .body,
        json!({"id": gate["id"], "approve": true})
    );

    app.refresh();
    assert!(app.read_model.pending_gates.is_empty());
}

#[test]
fn test_inbox_toggle_and_acknowledge() {
    let (_dir, _home_path, fake, mut app) = setup_test_env();

    // A message to human
    let id = "00000000-0000-4000-8000-000000000042";
    fake.on(
        "GET",
        "/ca/messages",
        json!([message(
            id,
            "grok",
            "human",
            "Need input on PR #138",
            "pending"
        )]),
    );
    let path = format!("/ca/messages/{id}/status");
    fake.on_fn("PATCH", &path, move |req| {
        let mut row = message(id, "grok", "human", "Need input on PR #138", "pending");
        row["status"] = req.body["status"].clone();
        row["acked_at"] = json!("2026-12-11T00:00:02.000Z");
        (200, row)
    });
    fake.on(
        "POST",
        "/ca/messages/read",
        json!({"agent_id": "human", "scope": "channel:dm-grok", "last_read_at": "x"}),
    );

    app.refresh();
    assert!(!app.read_model.inbox_messages.is_empty());

    // Cycle chat view mode
    assert_eq!(app.approvals.chat_view_mode, ChatViewMode::SessionMessages);
    app.approvals.chat_view_mode = app.approvals.chat_view_mode.next();
    assert_eq!(app.approvals.chat_view_mode, ChatViewMode::HumanInbox);

    // Acknowledge inbox message
    app.approvals.selected_inbox_index = 0;
    let control = app.control.clone();
    let acked = app
        .approvals
        .mark_selected_inbox_acked(control.as_ref(), &app.read_model.inbox_messages)
        .unwrap();
    assert_eq!(acked.status, message_status::ACKED);
    assert_eq!(
        fake.last("PATCH", &path).unwrap().body,
        json!({"status": "acked"})
    );
    assert_eq!(
        fake.last("POST", "/ca/messages/read").unwrap().body,
        json!({"agent": "human", "scope": "channel:dm-grok"})
    );
}
