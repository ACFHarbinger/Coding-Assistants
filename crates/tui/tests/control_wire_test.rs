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
    let err = control.list_settings_backups().unwrap_err();
    assert_eq!(err, ControlError::NotAvailable("settings_list_backups"));
    assert_eq!(
        err.to_string(),
        "not available from control yet: settings_list_backups"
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

#[test]
fn proposed_routes_are_listed_for_the_settings_lane() {
    let names: Vec<&str> = PROPOSED_ROUTES.iter().map(|r| r.0).collect();
    for name in [
        "settings_list_agent_budgets",
        "settings_update",
        "settings_update_tui",
        "settings_list_backups",
        "settings_restore_backup",
        "settings_quarantine",
        "settings_reset_workspace_overrides",
        "settings_remove_profile",
        "settings_set_workspace_default_profile",
        "settings_set_default_workspace",
        "settings_set_default_session",
    ] {
        assert!(names.contains(&name), "{name} missing from PROPOSED_ROUTES");
    }
}
