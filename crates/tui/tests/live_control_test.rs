//! Manual check against a real CA control (Python, `ca control serve`).
//! Ignored by default; run it with a control started on a temp `CA_HOME`:
//!
//! ```sh
//! CA_TUI_LIVE_URL=http://127.0.0.1:<port> [CA_TUI_LIVE_TOKEN=<token>] \
//!   cargo test -p tui --offline --test live_control_test -- --ignored --nocapture
//! ```
//!
//! It writes through the TUI's own calls (session, sends, purge, settings)
//! plus a few seed rows the TUI never writes (team, memory, a profile, a
//! budget), then loads the read model.

use serde_json::json;
use std::path::Path;
use tui::control::http::ControlClient;
use tui::control::*;
use tui::HubReadModel;

#[test]
#[ignore = "needs a running CA control: set CA_TUI_LIVE_URL"]
fn live_control_round_trip() {
    let Ok(url) = std::env::var("CA_TUI_LIVE_URL") else {
        eprintln!("CA_TUI_LIVE_URL is not set; skipped");
        return;
    };
    let config = ControlConfig::new(url, std::env::var("CA_TUI_LIVE_TOKEN").ok());
    let control = HttpControl::new(config.clone());
    let raw = ControlClient::new(config);
    let ws = "/tmp/tui-live-workspace";

    // Seed rows the TUI does not write itself.
    for id in ["claude", "grok"] {
        let _: serde_json::Value = raw
            .send(
                "hub_set_team_member",
                "PATCH",
                "/ca/team",
                &[],
                Some(&json!({"id": id, "enrolled": true})),
            )
            .expect("enroll");
    }
    let _: serde_json::Value = raw
        .send(
            "hub_write_memory",
            "POST",
            "/ca/memory",
            &[],
            Some(&json!({"tier": "semantic", "scope": "global", "agent": "claude",
                         "title": "Live convention", "body": "Keep files under 500 lines.", "tags": ["live"]})),
        )
        .expect("write memory");

    // The TUI's own writes.
    let session = control
        .create_work_session(
            "live-session",
            Some(&["claude".to_string(), "grok".to_string()]),
            None,
        )
        .expect("create session");
    let sent = control
        .send_message(
            "human",
            "claude",
            "message",
            "hello from the TUI",
            None,
            Some(ws),
            None,
        )
        .expect("send message");
    assert_eq!(sent.workspace_path.as_deref(), Some(ws));
    let posted = control
        .send_session_message(
            "human",
            &session.id,
            &["claude".into()],
            "session hello",
            None,
            None,
            None,
        )
        .expect("session message");
    assert_eq!(posted.len(), 1);
    let tagged = control
        .send_tagged_message(&TaggedSend {
            from: "human",
            to: &["claude".to_string()],
            is_task: true,
            body: "a goal",
            ..TaggedSend::default()
        })
        .expect("tagged send");
    assert_eq!(tagged[0].policy_decision, "accepted");
    let inbox_row = control
        .send_message("grok", "human", "message", "need input", None, None, None)
        .expect("message to human");
    let acked = control
        .set_message_status(&inbox_row.id, message_status::ACKED)
        .expect("ack");
    assert_eq!(acked.status, "acked");
    control
        .mark_read("human", "channel:dm-grok")
        .expect("mark read");

    // The list paths, as `ca tui` loads them.
    let model = HubReadModel::load(&control, Some(Path::new(ws)), Some(&session.id)).expect("load");
    eprintln!(
        "sessions={} agents={} team={} channel={} inbox={} tasks={} gates={} wakes={} settings_audit={} audit={} metrics={} profiles={} budgets={} backups={} load={:?}",
        model.work_sessions.len(), model.all_agents.len(), model.team_members.len(),
        model.channel_messages.len(), model.inbox_messages.len(), model.tasks.len(),
        model.pending_gates.len(), model.pending_wakes.len(), model.audit_events.len(),
        model.all_audit_events.len(), model.agent_metrics.len(), model.profiles.len(),
        model.agent_budgets.len(), model.backups.len(), model.settings_load.status,
    );
    assert!(model.work_sessions.iter().any(|s| s.id == session.id));
    assert!(model.team_members.iter().any(|a| a.id == "claude"));
    assert_eq!(model.channel_messages.len(), 1, "the session post");
    assert!(model.inbox_messages.iter().any(|m| m.id == inbox_row.id));
    assert_eq!(model.effective_settings.tui.prefix_chord, "ctrl+b");

    // The reads `load` tolerates failing are checked one by one here.
    assert!(!control.data_dir().expect("data dir").is_empty());
    control
        .list_pending_gate_approvals(Some("pending"))
        .expect("gates");
    control.list_wakes(None, true).expect("wakes");
    control.list_agent_metrics().expect("metrics");
    control.list_profiles().expect("profiles");
    control.list_audit_events(false).expect("audit");
    control.list_messages(Some("human"), None).expect("inbox");
    control.list_team_members().expect("team");
    // No gate is pending, so resolving one is the route's own not-found (the body was accepted).
    match control.resolve_gate_approval("no-such-gate", true) {
        Err(ControlError::Refused {
            status: 404,
            message,
        }) => assert!(message.starts_with("not found"), "{message}"),
        other => panic!("expected a 404 refusal, got {other:?}"),
    }

    let found = control.search_memories("500 lines").expect("search");
    assert_eq!(found.len(), 1);
    let listed = control
        .list_memories(Some("global"), None, None, true)
        .expect("list memories");
    assert!(listed
        .iter()
        .any(|m| m.title.as_deref() == Some("Live convention")));

    // A purge through the danger route, then its audit row.
    let purged = control.purge_workspace_transcript(ws).expect("purge");
    assert_eq!(purged, 1);
    assert_eq!(
        control
            .purge_workspace_memories(ws)
            .expect("purge memories"),
        0
    );
    let both = control.purge_workspace_data(ws).expect("purge all");
    assert_eq!((both.messages, both.memories), (0, 0));
    let audit = control
        .list_settings_audit_events()
        .expect("settings audit");
    assert!(!audit.is_empty());

    // The settings routes. Seed a profile and a budget the TUI never writes.
    let _: serde_json::Value = raw
        .send(
            "settings_upsert_profile",
            "POST",
            "/ca/settings/profiles",
            &[],
            Some(
                &json!({"profile": {"name": "live", "provider": "claude", "model": null,
                         "base_url": null, "secret": {"kind": "env_var", "name": "LIVE_KEY"}}}),
            ),
        )
        .expect("upsert profile");
    let _: serde_json::Value = raw
        .send(
            "settings_set_agent_budget",
            "PUT",
            "/ca/settings/agent-budgets",
            &[],
            Some(&json!({"agent_id": "grok", "limit_units": 250})),
        )
        .expect("set budget");
    let model = HubReadModel::load(&control, Some(Path::new(ws)), None).expect("reload");
    assert_eq!(model.profiles[0].secret_badge, "Env Var $LIVE_KEY");
    assert_eq!(model.agent_budgets.len(), 1);
    assert_eq!(
        (
            model.agent_budgets[0].agent_id.as_str(),
            model.agent_budgets[0].limit_units
        ),
        ("grok", 250.0)
    );

    let eff = control.update_backup_retention(None, 5).expect("retention");
    assert_eq!((eff.backup_retention, eff.workspace.as_deref()), (5, None));
    let eff = control
        .update_backup_retention(Some(ws), 2)
        .expect("ws retention");
    assert_eq!(
        (eff.backup_retention, eff.backup_retention_status),
        (2, FieldStatus::Override)
    );
    match control.update_backup_retention(None, 21) {
        Err(ControlError::Refused {
            status: 400,
            message,
        }) => assert!(message.contains("outside 1..=20"), "{message}"),
        other => panic!("expected a 400 refusal, got {other:?}"),
    }
    let eff = control.set_default_workspace(Some(ws)).expect("default ws");
    assert_eq!(eff.default_workspace.as_deref(), Some(ws));
    let eff = control
        .set_default_session(Some(ws), Some(&session.id))
        .expect("default session");
    assert_eq!(eff.default_session.as_deref(), Some(session.id.as_str()));
    let eff = control
        .set_workspace_default_profile(ws, "claude", "live")
        .expect("workspace profile");
    let claude = eff
        .harnesses
        .iter()
        .find(|h| h.harness == "claude")
        .unwrap();
    assert_eq!(claude.default_profile.as_deref(), Some("live"));
    assert_eq!(claude.default_profile_status, FieldStatus::Override);
    assert!(control.remove_profile("live").expect("remove").is_empty());
    let fields: Vec<String> = control
        .list_settings_audit_events()
        .expect("settings audit")
        .into_iter()
        .map(|e| e.path)
        .collect();
    for field in [
        "storage.backup_retention",
        "general.default_workspace",
        "general.default_session",
        "workspace.default_profile.claude",
        "orchestration.agent_budget",
    ] {
        assert!(fields.iter().any(|f| f == field), "{field} in {fields:?}");
    }

    // The recovery routes, on a file that loaded: every save above backed the file up, a
    // restore needs one of those names, and the quarantine refuses.
    let eff = control
        .update_tui_settings(&TuiPatch {
            prefix_chord: Some("Ctrl+A".into()),
            high_contrast: Some(false),
            ..TuiPatch::default()
        })
        .expect("tui settings");
    assert_eq!(eff.tui.prefix_chord, "ctrl+a");
    assert!(!eff.tui.high_contrast);
    let eff = control.reset_workspace_overrides(ws).expect("reset");
    assert_eq!(eff.backup_retention_status, FieldStatus::Inherited);
    let backups = control.list_settings_backups().expect("backups");
    assert!(!backups.is_empty(), "saves back the file up");
    let restored = control
        .restore_settings_backup(&backups[0])
        .expect("restore");
    assert_eq!(restored, backups[0]);
    match control.restore_settings_backup("../settings.toml") {
        Err(ControlError::Refused { status: 400, .. }) => {}
        other => panic!("expected a 400 refusal, got {other:?}"),
    }
    match control.quarantine_settings() {
        Err(ControlError::Refused {
            status: 409,
            message,
        }) => {
            assert!(message.contains("only for unusable"), "{message}")
        }
        other => panic!("expected a 409 refusal, got {other:?}"),
    }
    let fields: Vec<String> = control
        .list_settings_audit_events()
        .expect("settings audit")
        .into_iter()
        .map(|e| e.path)
        .collect();
    for field in ["tui.prefix_chord", "workspace-overrides", "settings.file"] {
        assert!(fields.iter().any(|f| f == field), "{field} in {fields:?}");
    }
}
