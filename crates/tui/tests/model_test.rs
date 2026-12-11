//! The read model loads from CA control (fake control, scripted answers).

mod support;

use serde_json::json;
use support::{golden_output, FakeControl};
use tempfile::tempdir;
use tui::HubReadModel;

#[test]
fn test_hub_read_model_loads_coherent_data() {
    let dir = tempdir().unwrap();
    let workspace_path = dir.path().join("test_ws");
    let ws_str = workspace_path.display().to_string();

    let fake = FakeControl::with_empty_hub();
    let mut session = golden_output("store_memory/hub_list_work_sessions.json", 0)[0].clone();
    session["name"] = json!("T2 Test Session");
    let session_id = session["id"].as_str().unwrap().to_string();
    fake.on("GET", "/ca/sessions", json!([session]));
    let mut effective = support::effective_missing_file();
    effective["default_workspace"] = json!(ws_str);
    effective["workspace"] = json!(ws_str);
    fake.on("GET", "/ca/settings/effective", effective);
    fake.on(
        "GET",
        "/ca/settings/audit-events",
        json!([{
            "id": "a1", "root_path": "settings", "path": "general.default_workspace",
            "operation": "set_default", "observed_at": "2026-12-11T00:00:00Z",
            "process_json": "{}", "content_hash": null, "previous_hash": null,
            "event_hash": "h1", "status": "approved",
        }]),
    );

    let control = fake.control();
    let read_model =
        HubReadModel::load(control.as_ref(), Some(&workspace_path), Some(&session_id)).unwrap();

    assert!(!read_model.work_sessions.is_empty());
    assert_eq!(read_model.work_sessions[0].name, "T2 Test Session");
    assert!(!read_model.audit_events.is_empty());
    assert_eq!(read_model.audit_events[0].path, "general.default_workspace");
    assert_eq!(
        read_model
            .effective_settings
            .default_workspace
            .as_deref()
            .unwrap(),
        ws_str
    );

    // The reads went to the routes with the hub's arguments.
    let effective_req = fake.last("GET", "/ca/settings/effective").unwrap();
    assert_eq!(effective_req.q("workspace"), Some(ws_str.as_str()));
    let channel = fake.last("GET", "/ca/channels/messages").unwrap();
    assert_eq!(
        channel.q("channel"),
        Some(format!("session:{session_id}").as_str())
    );
    assert_eq!(channel.q("limit"), Some("50"));
    assert_eq!(
        fake.last("GET", "/ca/messages").unwrap().q("to"),
        Some("human")
    );
    let gates = fake.last("GET", "/ca/roles/gate-approvals").unwrap();
    assert_eq!(gates.q("status"), Some("pending"));
    assert_eq!(
        fake.last("GET", "/ca/wakes").unwrap().q("pending_only"),
        Some("true")
    );
    assert_eq!(
        fake.last("GET", "/ca/audit").unwrap().q("pending_only"),
        Some("false")
    );
    // No token was configured, so none is sent (control refuses one before accounts exist).
    assert!(effective_req.header("authorization").is_none());
    assert!(fake.writes().is_empty(), "loading must not write");
}

#[test]
fn test_hub_read_model_reports_an_unreadable_home() {
    // Control answers 500 when it cannot open the hub (e.g. its data dir is a file).
    let fake = FakeControl::with_empty_hub();
    fake.on_status(
        "GET",
        "/ca/sessions",
        500,
        json!({"error": "io: Not a directory (os error 20)"}),
    );
    let control = fake.control();
    let err = HubReadModel::load(control.as_ref(), None, None).unwrap_err();
    assert!(err.to_string().contains("Not a directory"), "{err}");

    // And with nothing listening at all (port 1 is privileged and unused here).
    let unreachable = tui::HttpControl::new(tui::ControlConfig::new("http://127.0.0.1:1", None));
    let err = HubReadModel::load(&unreachable, None, None).unwrap_err();
    assert!(matches!(err, tui::ControlError::Unreachable(_)), "{err:?}");
}

#[test]
fn test_routes_control_lacks_fall_back_to_empty() {
    // A control without the backup route (an older one), and a budget list that is
    // overseer-only: the model still loads.
    let fake = FakeControl::with_empty_hub();
    fake.on_status(
        "GET",
        "/ca/settings/agent-budgets",
        403,
        json!({"error": "overseer role required"}),
    );
    let control = fake.control();
    let model = HubReadModel::load(control.as_ref(), None, None).unwrap();
    assert!(model.agent_budgets.is_empty());
    assert!(model.backups.is_empty());
    assert!(fake.last("GET", "/ca/settings/agent-budgets").is_some());
    assert!(fake.last("GET", "/ca/settings/backups").is_some());
    let err = control.list_settings_backups().unwrap_err();
    assert_eq!(
        err.to_string(),
        "not available from control yet: settings_list_backups"
    );
}
