//! S7 (#133): a wrong or empty typed confirmation must not purge transcripts,
//! memories, or settings. The gate is `DangerModalState::execute`. This is
//! not a UI harness. With the TUI on CA control, "nothing deleted" means no
//! request reached control at all.

mod support;

use std::path::Path;
use support::FakeControl;
use tempfile::tempdir;
use tui::app::danger_ops::{DangerAction, DangerModalState};
use tui::control::Control;

fn reject(danger: &mut DangerModalState, store: &dyn Control, workspace: &Path, typed: &str) {
    danger.input_text = typed.to_string();
    let err = danger
        .execute(store, Some(workspace))
        .expect_err("mismatched confirmation must not run the action");
    assert!(err.to_string().contains("exactly to confirm"), "{err}");
    assert!(
        danger.is_open,
        "a rejected confirmation stays on the dialog"
    );
}

#[test]
fn wrong_or_empty_confirmation_does_not_delete_data() {
    let dir = tempdir().unwrap();
    let workspace = dir.path().join("my-workspace");
    std::fs::create_dir(&workspace).unwrap();

    // Every destructive route answers success, so only the gate can stop a call.
    let fake = FakeControl::with_empty_hub();
    for path in [
        "/ca/settings/danger/purge-transcript",
        "/ca/settings/danger/purge-memories",
    ] {
        fake.on("POST", path, serde_json::json!(1));
    }
    fake.on(
        "POST",
        "/ca/settings/danger/purge-workspace",
        serde_json::json!({"messages": 1, "memories": 1}),
    );
    fake.on(
        "POST",
        "/ca/settings/danger/reset-workspace",
        support::effective_missing_file(),
    );
    fake.on("DELETE", "/ca/settings/profiles", serde_json::json!([]));
    let control = fake.control();

    let mut danger = DangerModalState::default();
    let actions = [
        DangerAction::PurgeTranscript,
        DangerAction::PurgeMemories,
        DangerAction::PurgeAllData,
        DangerAction::ResetWorkspaceOverrides,
        DangerAction::DeleteProfile("kept-profile".into()),
    ];
    for action in actions {
        let target = match &action {
            DangerAction::DeleteProfile(name) => name.clone(),
            _ => "my-workspace".into(),
        };
        danger.open(action, target);
        reject(&mut danger, control.as_ref(), &workspace, "");
        reject(&mut danger, control.as_ref(), &workspace, "   ");
        reject(&mut danger, control.as_ref(), &workspace, "nope");
    }

    assert!(
        fake.requests().is_empty(),
        "a rejected confirmation must not call control: {:?}",
        fake.requests()
    );
}
