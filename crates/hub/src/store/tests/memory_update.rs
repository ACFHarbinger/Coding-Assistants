//! `update_memory` / `patch_memory` tests (edit in place, keep id and tier).

use super::super::*;
use tempfile::tempdir;

fn seed(store: &HubStore) -> MemoryRecord {
    store
        .write_memory(
            MemoryTier::Episodic,
            MemoryScope::Global,
            Some("cross/claude"),
            None,
            Some("original title"),
            "original body",
            &["a".to_string(), "b".to_string()],
        )
        .unwrap()
}

#[test]
fn patch_memory_changes_only_supplied_fields() {
    let dir = tempdir().unwrap();
    let store = HubStore::open(dir.path()).unwrap();
    let rec = seed(&store);

    let edited = store
        .patch_memory(&rec.id, None, Some("edited body"), None)
        .unwrap();
    assert_eq!(edited.id, rec.id);
    assert_eq!(edited.tier, "episodic");
    assert_eq!(edited.agent_id.as_deref(), Some("cross/claude"));
    assert_eq!(edited.title.as_deref(), Some("original title"));
    assert_eq!(edited.body, "edited body");
    assert_eq!(edited.tags_json, rec.tags_json);

    let retitled = store
        .patch_memory(&rec.id, Some("new title"), None, Some(&["c".to_string()]))
        .unwrap();
    assert_eq!(retitled.title.as_deref(), Some("new title"));
    assert_eq!(retitled.body, "edited body");
    assert_eq!(retitled.tags_json, "[\"c\"]");
    assert_eq!(retitled.created_at, rec.created_at);

    let cleared = store
        .patch_memory(&rec.id, Some(""), None, Some(&[]))
        .unwrap();
    assert_eq!(cleared.title, None);
    assert_eq!(cleared.tags_json, "[]");
}

#[test]
fn patch_memory_rejects_missing_id_and_empty_body() {
    let dir = tempdir().unwrap();
    let store = HubStore::open(dir.path()).unwrap();
    let rec = seed(&store);

    assert!(matches!(
        store.patch_memory("does-not-exist", None, Some("x"), None),
        Err(HubError::NotFound(_))
    ));
    assert!(matches!(
        store.patch_memory(&rec.id, None, Some("   "), None),
        Err(HubError::Invalid(_))
    ));
    assert_eq!(
        store.get_memory(&rec.id).unwrap().unwrap().body,
        "original body"
    );
}

#[test]
fn patched_body_is_found_by_lexical_search() {
    let dir = tempdir().unwrap();
    let store = HubStore::open(dir.path()).unwrap();
    let rec = seed(&store);

    store
        .patch_memory(&rec.id, None, Some("zebra-quartz marker"), None)
        .unwrap();
    let hits = store.search_memories("zebra-quartz").unwrap();
    assert_eq!(hits.len(), 1);
    assert_eq!(hits[0].id, rec.id);
    assert!(store.search_memories("original body").unwrap().is_empty());
}

#[test]
fn slash_agent_id_handoff_writes_sanitized_filename() {
    let dir = tempdir().unwrap();
    let store = HubStore::open(dir.path()).unwrap();
    store
        .register_agent("cross/claude", "Claude Cross")
        .unwrap();
    store.set_agent_budget("cross/claude", 10.0).unwrap();
    let paused = store
        .pause_for_budget("cross/claude", None, "obj", "done", "left", None)
        .unwrap();
    assert!(paused.summary_path.exists());
    assert!(paused
        .summary_path
        .file_name()
        .unwrap()
        .to_string_lossy()
        .contains("cross__claude.md"));

    let shutdown = store
        .record_shutdown("cross/claude", None, "test objective", "user stop", None)
        .unwrap();
    assert!(shutdown.summary_path.exists());
    assert!(shutdown
        .summary_path
        .file_name()
        .unwrap()
        .to_string_lossy()
        .contains("cross__claude-shutdown.md"));
}
