//! The TUI's wire types decode every recorded answer of the routes it calls
//! (`fixtures/golden/`, recorded from the Rust hub, which the Python routes
//! replay byte for byte), and the HTTP client speaks to control correctly.

mod support;

use serde::de::DeserializeOwned;
use serde_json::{json, Value};
use support::{fill, golden_cases, golden_named, FakeControl};
use tui::control::*;

/// Decode every case's `output`. Cases that recorded an error (no output,
/// or `{"error": ...}`) are refusals, not answers, and are skipped.
fn decode_all<T: DeserializeOwned>(rel: &str) -> usize {
    let mut decoded = 0;
    for (i, case) in golden_cases(rel).into_iter().enumerate() {
        let Some(output) = case.get("output") else {
            continue;
        };
        if output.is_null() || output.get("error").is_some() {
            continue;
        }
        serde_json::from_value::<T>(fill(output.clone()))
            .unwrap_or_else(|e| panic!("{rel} case {i}: {e}"));
        decoded += 1;
    }
    assert!(decoded > 0, "{rel}: no case decoded");
    decoded
}

#[test]
fn golden_hub_answers_decode_into_the_tui_types() {
    decode_all::<Vec<WorkSessionRecord>>("store_memory/hub_list_work_sessions.json");
    decode_all::<WorkSessionRecord>("store_memory/hub_create_work_session.json");
    decode_all::<Vec<AgentRecord>>("store_work/hub_list_agents.json");
    decode_all::<Vec<AgentRecord>>("store_memory/hub_list_team_members.json");
    decode_all::<Vec<MessageRecord>>("store_memory/hub_list_channel_messages.json");
    decode_all::<Vec<MessageRecord>>("store_memory/hub_list_messages.json");
    decode_all::<MessageRecord>("store_memory/hub_send_message.json");
    decode_all::<Vec<MessageRecord>>("store_memory/hub_send_session_message.json");
    decode_all::<MessageRecord>("store_memory/hub_set_message_status.json");
    decode_all::<Vec<SendOutcome>>("store_memory/hub_send_tagged_message.json");
    decode_all::<Vec<TaskRecord>>("store_work/hub_list_tasks.json");
    decode_all::<Vec<PendingGateApproval>>("store_work/hub_list_pending_gate_approvals.json");
    decode_all::<PendingGateApproval>("store_work/hub_resolve_gate_approval.json");
    decode_all::<Vec<WakeRecord>>("store_memory/hub_request_team_wakes.json");
    decode_all::<Vec<AuditEvent>>("store_memory/hub_list_audit_events.json");
    decode_all::<Vec<AgentMetrics>>("store_work/hub_list_agent_metrics.json");
    decode_all::<Vec<BudgetStatus>>("store_work/settings_list_agent_budgets.json");
    decode_all::<Vec<MemoryRecord>>("store_memory/hub_list_memories.json");
    decode_all::<Vec<MemoryRecord>>("store_memory/hub_search_memories.json");

    let events: Vec<AuditEvent> =
        serde_json::from_value(golden_named("audit/shape.json", "events")).unwrap();
    assert_eq!(events.len(), 10);
}

#[test]
fn golden_settings_answers_decode_into_the_tui_types() {
    for key in ["global", "workspace", "missingFile", "unknownWorkspace"] {
        let value = golden_named("keyring_settings/effective.json", key);
        let eff: EffectiveSettings =
            serde_json::from_value(value).unwrap_or_else(|e| panic!("effective.json {key}: {e}"));
        if key == "global" {
            assert!(!eff.profiles.is_empty());
            let profiles: Vec<ProfileSnapshot> = eff.profiles.clone();
            assert_eq!(profiles[0].secret_badge, "Env Var $XAI_API_KEY");
            assert_eq!(eff.harnesses[0].harness, "claude");
        }
    }
    let mut seen = std::collections::BTreeSet::new();
    for case in golden_cases("keyring_settings/load-errors.json") {
        let status: LoadStatus = serde_json::from_value(case["load"].clone()).unwrap();
        seen.insert(match status {
            LoadStatus::Invalid { reason } | LoadStatus::Unreadable { reason } => {
                assert!(!reason.is_empty());
                case["load"]["status"].as_str().unwrap().to_string()
            }
            other => format!("{other:?}").to_lowercase(),
        });
    }
    assert_eq!(
        seen.into_iter().collect::<Vec<_>>(),
        ["invalid", "loaded", "unreadable"]
    );
    let loaded: LoadStatus = serde_json::from_value(json!({"status": "loaded"})).unwrap();
    assert_eq!(loaded, LoadStatus::Loaded);
    let missing: LoadStatus = serde_json::from_value(json!({"status": "missing"})).unwrap();
    assert_eq!(missing, LoadStatus::Missing);
}

#[test]
fn the_client_sends_host_token_and_encoded_query() {
    let fake = FakeControl::start();
    fake.on("GET", "/ca/memory/search", json!([]));
    fake.on("PATCH", "/ca/messages/abc-1/status", Value::Null);
    let control = HttpControl::new(ControlConfig::new(fake.url(), Some("tok-123".into())));

    control.search_memories("a+b c&d=é").unwrap();
    let req = fake.last("GET", "/ca/memory/search").unwrap();
    assert_eq!(req.q("query"), Some("a+b c&d=é"));
    assert_eq!(req.header("authorization"), Some("Bearer tok-123"));
    let port = fake.url().rsplit(':').next().unwrap().to_string();
    assert_eq!(
        req.header("host"),
        Some(format!("127.0.0.1:{port}").as_str())
    );
    assert_eq!(req.header("content-length"), None, "a GET sends no body");

    // A JSON null answer where a record was expected is a bad response, not a panic.
    let err = control.set_message_status("abc-1", "acked").unwrap_err();
    assert!(matches!(err, ControlError::BadResponse(_)), "{err:?}");
    let req = fake.last("PATCH", "/ca/messages/abc-1/status").unwrap();
    assert_eq!(req.header("content-type"), Some("application/json"));
    assert_eq!(req.body, json!({"status": "acked"}));
}

#[test]
fn route_level_404_is_not_available_and_others_are_refusals() {
    let fake = FakeControl::start();
    fake.on_status(
        "GET",
        "/ca/tasks",
        404,
        json!({"error": "not found: task-9"}),
    );
    fake.on_status(
        "GET",
        "/ca/settings/effective",
        401,
        json!({"error": "authentication required"}),
    );
    fake.on_status(
        "GET",
        "/ca/agents",
        405,
        json!({"error": "method not allowed"}),
    );
    let control = fake.control();

    // An unrouted path: the fake answers as control's router does.
    let err = control.list_profiles().unwrap_err();
    assert_eq!(err, ControlError::NotAvailable("settings_list_profiles"));
    assert_eq!(
        err.to_string(),
        "not available from control yet: settings_list_profiles"
    );
    let err = control.list_agents().unwrap_err();
    assert_eq!(err, ControlError::NotAvailable("hub_list_agents"));

    let err = control.list_tasks().unwrap_err();
    assert_eq!(
        err,
        ControlError::Refused {
            status: 404,
            message: "not found: task-9".into()
        }
    );
    let err = control.effective_settings(None).unwrap_err();
    assert_eq!(err.to_string(), "authentication required");
}

/// The five calls that used to be proposed routes (`PATCH /ca/settings/tui`,
/// `POST /ca/settings/danger/reset-workspace`, `GET /ca/settings/backups`,
/// `POST /ca/settings/backups/restore`, `POST /ca/settings/quarantine`) go where
/// control serves them. Answers are the Python routes' (`test_settings_tui_routes.py`).
#[test]
fn the_tui_settings_calls_use_the_routes_control_serves() {
    let fake = FakeControl::start();
    let ws = "/work/alpha";
    let mut tui_changed = support::effective_missing_file();
    tui_changed["tui"] = json!({
        "prefix_chord": "ctrl+a", "unicode_fallback": false,
        "bell_notification": true, "high_contrast": false,
    });
    let reset = support::effective_missing_file();
    fake.on("PATCH", "/ca/settings/tui", tui_changed);
    fake.on("POST", "/ca/settings/danger/reset-workspace", reset);
    fake.on(
        "GET",
        "/ca/settings/backups",
        json!([
            "settings-20261211T000002000Z.toml",
            "settings-20261211T000001000Z.toml"
        ]),
    );
    fake.on(
        "POST",
        "/ca/settings/backups/restore",
        json!("settings-20261211T000001000Z.toml"),
    );
    fake.on(
        "POST",
        "/ca/settings/quarantine",
        json!("settings.toml.invalid.20261211T000003Z"),
    );
    let control = fake.control();

    let eff = control
        .update_tui_settings(&TuiPatch {
            prefix_chord: Some("ctrl+a".into()),
            high_contrast: Some(false),
            ..TuiPatch::default()
        })
        .unwrap();
    assert_eq!(
        (eff.tui.prefix_chord.as_str(), eff.tui.high_contrast),
        ("ctrl+a", false)
    );
    assert_eq!(
        fake.last("PATCH", "/ca/settings/tui").unwrap().body,
        json!({"prefix_chord": "ctrl+a", "high_contrast": false})
    );

    let eff = control.reset_workspace_overrides(ws).unwrap();
    assert_eq!(eff.backup_retention_status, FieldStatus::Inherited);
    assert_eq!(
        fake.last("POST", "/ca/settings/danger/reset-workspace")
            .unwrap()
            .body,
        json!({"workspace": ws})
    );
    // One call, not one per field.
    assert_eq!(fake.writes().len(), 2);

    let names = control.list_settings_backups().unwrap();
    assert_eq!(names.len(), 2);
    assert!(names[0] > names[1], "newest first");
    let restored = control.restore_settings_backup(&names[1]).unwrap();
    assert_eq!(restored, names[1]);
    assert_eq!(
        fake.last("POST", "/ca/settings/backups/restore")
            .unwrap()
            .body,
        json!({"name": names[1]})
    );
    let moved = control.quarantine_settings().unwrap();
    assert_eq!(moved, "settings.toml.invalid.20261211T000003Z");
    let sent = fake.last("POST", "/ca/settings/quarantine").unwrap();
    assert_eq!(sent.body, json!({}), "the quarantine sends no body");

    // A refusal is control's text, not "not available".
    fake.on_status(
        "POST",
        "/ca/settings/backups/restore",
        400,
        json!({"error": "invalid settings: backup name must be a plain settings-*.toml file name"}),
    );
    let err = control.restore_settings_backup("../x.toml").unwrap_err();
    assert_eq!(
        err,
        ControlError::Refused {
            status: 400,
            message: "invalid settings: backup name must be a plain settings-*.toml file name"
                .into()
        }
    );
    fake.on_status(
        "POST",
        "/ca/settings/quarantine",
        409,
        json!({"error": "quarantine is only for unusable settings files"}),
    );
    let err = control.quarantine_settings().unwrap_err();
    assert_eq!(
        err.to_string(),
        "quarantine is only for unusable settings files"
    );
}

/// The settings routes the TUI calls, with control's method, path and body
/// (`control/src/agents/routes/settings.py`). Answers are the Python routes'
/// (`test_settings_write_routes.py`), recorded on a temp `CA_HOME`.
#[test]
fn settings_calls_use_the_routes_control_serves() {
    let fake = FakeControl::start();
    let ws = "/work/alpha";
    let mut global = support::effective_missing_file();
    global["default_workspace"] = json!(ws);
    global["backup_retention"] = json!(5);
    let mut scoped = global.clone();
    scoped["workspace"] = json!(ws);
    scoped["default_session"] = json!("feature_session");
    scoped["default_session_status"] = json!("override");
    let budget = json!({"agent_id": "gemini", "limit_units": 1000.0, "spent_units": 0.0,
                        "paused": false, "updated_at": "2026-12-11T06:46:37.241549826+00:00"});
    fake.on("GET", "/ca/settings/agent-budgets", json!([budget]));
    fake.on("PATCH", "/ca/settings", global.clone());
    fake.on("PUT", "/ca/settings/default-workspace", global);
    fake.on("PUT", "/ca/settings/default-session", scoped.clone());
    fake.on("PUT", "/ca/settings/workspace-default-profile", scoped);
    fake.on("DELETE", "/ca/settings/profiles", json!([]));
    let control = fake.control();

    let budgets = control.list_agent_budgets().unwrap();
    assert_eq!(
        (budgets[0].agent_id.as_str(), budgets[0].limit_units),
        ("gemini", 1000.0)
    );
    let eff = control.update_backup_retention(None, 5).unwrap();
    assert_eq!((eff.backup_retention, eff.workspace), (5, None));
    control.update_backup_retention(Some(ws), 2).unwrap();
    let eff = control.set_default_workspace(Some(ws)).unwrap();
    assert_eq!(eff.default_workspace.as_deref(), Some(ws));
    let eff = control
        .set_default_session(Some(ws), Some("feature_session"))
        .unwrap();
    assert_eq!(eff.default_session_status, FieldStatus::Override);
    control
        .set_workspace_default_profile(ws, "claude", "work")
        .unwrap();
    assert!(control.remove_profile("work").unwrap().is_empty());

    let sent: Vec<(String, String, Value)> = fake
        .writes()
        .into_iter()
        .map(|r| (r.method, r.path, r.body))
        .collect();
    let expect = |m: &str, p: &str, b: Value| (m.to_string(), p.to_string(), b);
    assert_eq!(
        sent,
        vec![
            expect(
                "PATCH",
                "/ca/settings",
                json!({"workspace": null, "patch": {"backup_retention": 5}})
            ),
            expect(
                "PATCH",
                "/ca/settings",
                json!({"workspace": ws, "patch": {"backup_retention": 2}})
            ),
            expect(
                "PUT",
                "/ca/settings/default-workspace",
                json!({"workspace": ws})
            ),
            expect(
                "PUT",
                "/ca/settings/default-session",
                json!({"workspace": ws, "session": "feature_session"})
            ),
            expect(
                "PUT",
                "/ca/settings/workspace-default-profile",
                json!({"workspace": ws, "harness": "claude", "profile": "work"})
            ),
            expect("DELETE", "/ca/settings/profiles", Value::Null),
        ]
    );
    let delete = fake.last("DELETE", "/ca/settings/profiles").unwrap();
    assert_eq!(delete.q("name"), Some("work"));

    // A store refusal is control's text, not "not available".
    fake.on_status(
        "PATCH",
        "/ca/settings",
        400,
        json!({"error": "invalid settings: storage.backup_retention 21 is outside 1..=20"}),
    );
    let err = control.update_backup_retention(None, 21).unwrap_err();
    assert_eq!(
        err,
        ControlError::Refused {
            status: 400,
            message: "invalid settings: storage.backup_retention 21 is outside 1..=20".into()
        }
    );
}
