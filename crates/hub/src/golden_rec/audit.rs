//! Golden recorder, lane P1 unit `audit` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/audit/.
//!
//! The Hub has one hash chain: the `audit_events` table. Settings changes, Danger
//! purges, wake resolutions, quota snapshots, permission relays, oversight and sync
//! replays all append to it through `insert_audit_event`. Event hashes cover random ids
//! and wall-clock timestamps, so a fresh run can never match a stored chain byte for
//! byte. Instead:
//!
//! * `chain.json` is the raw chain from one run, written once (when it is missing, or
//!   when `CA_GOLDEN_AUDIT_RERECORD=1` is set together with `CA_GOLDEN_RECORD=1`). Every
//!   run re-validates it: canonical bytes rebuilt from the stored columns, their SHA-256,
//!   the previous-hash links, content-hash inputs, and `verify_audit_chain` on a hub.db
//!   rebuilt from the stored rows.
//! * `tampered.json` is derived from `chain.json` alone (pure function plus
//!   `verify_audit_chain`), so it is byte-compared with `check_or_record`.
//! * `shape.json` is a fresh run with ids, times and hashes replaced by placeholders,
//!   byte-compared with `check_or_record`.
//! * `algorithm.md` is hand-written prose beside the fixtures.

use crate::golden::{self, check_or_record, fixture_path, recording, to_fixture_text, Normalizer};
use crate::store::sha256_hex;
use crate::{HubStore, QuotaSnapshot, WakeStatus};
use rusqlite::types::{Value as SqlValue, ValueRef};
use rusqlite::Connection;
use serde_json::{json, Map, Value};
use std::collections::HashMap;
use std::path::Path;

const AREA: &str = "audit";
/// Set together with `CA_GOLDEN_RECORD=1` to replace the raw `chain.json`.
const RERECORD_ENV: &str = "CA_GOLDEN_AUDIT_RERECORD";
/// Synthetic watched workspace; never touched on disk.
const WORKSPACE: &str = "/srv/golden-workspace";
/// Keys of the canonical object hashed into `event_hash`, in serialized (sorted) order.
const CANONICAL_KEYS: [&str; 8] = [
    "content_hash",
    "id",
    "observed_at",
    "operation",
    "path",
    "previous_hash",
    "process_json",
    "root_path",
];

/// One fresh run of the chain plus the bytes behind each caller-supplied content hash.
struct Fresh {
    _dir: tempfile::TempDir,
    data_dir: String,
    rows: Vec<Map<String, Value>>,
    content_inputs: HashMap<String, (String, &'static str)>,
}

/// Same shape as `ca audit watch`'s `audit_process_context()`, with synthetic values.
fn watch_process() -> String {
    json!({
        "pid": 4242,
        "exe": "/usr/local/bin/ca",
        "cmdline": ["ca", "audit", "watch", WORKSPACE],
        "attribution": "observer_process; originating_writer_not_available_in_user_space_notify"
    })
    .to_string()
}

fn build_fresh_chain() -> Fresh {
    let dir = tempfile::tempdir().expect("tempdir");
    let data = dir.path().join("hub");
    let store = HubStore::open(&data).expect("open hub");
    assert!(
        store.list_audit_events(false).unwrap().is_empty(),
        "a new hub starts with an empty audit chain"
    );
    let ws = Path::new(WORKSPACE);
    let mut content_inputs = HashMap::new();
    // `ca audit watch` hashes the file bytes with SHA-256 (cli helpers::audit_file_hash).
    let watch_source = "sha256 of the file bytes (ca audit watch, audit_file_hash)";
    let mut file_hash = |bytes: &str| {
        let hash = sha256_hex(bytes.as_bytes());
        content_inputs.insert(hash.clone(), (bytes.to_string(), watch_source));
        hash
    };
    let v1 = file_hash("fn main() {}\n");
    let v2 = file_hash("# Résumé ✓\n\n\t\"quoted\" line\n");

    // 1-3: observed filesystem changes (pending, content hash from the file).
    store
        .record_audit_event(
            ws,
            Path::new("src/main.rs"),
            "created",
            &watch_process(),
            Some(&v1),
        )
        .unwrap();
    let quarantined = store
        .record_audit_event(
            ws,
            Path::new("notes/résumé ✓.md"),
            "modified",
            &watch_process(),
            Some(&v2),
        )
        .unwrap();
    // A removed file can no longer be read, so the watcher passes no hash.
    store
        .record_audit_event(
            ws,
            Path::new("notes/old.md"),
            "removed",
            &watch_process(),
            None,
        )
        .unwrap();
    // 4: settings change (approved immediately).
    store
        .record_settings_audit_event("tui.high_contrast", "global", "true")
        .unwrap();
    // 5: team role change (settings-style row).
    store.upsert_agent("grok", "Grok").unwrap();
    store.set_agent_role("grok", Some("reviewer")).unwrap();
    // 6: Danger purge, audit row written in the purge's own transaction.
    store.purge_messages_in_workspace_with_audit(ws).unwrap();
    // 7: human resolution of a gated wake.
    let wake = store
        .request_wake("grok", Some("slice"), None, true)
        .unwrap();
    store
        .set_wake_status_via(&wake.id, WakeStatus::Delivered, "telegram")
        .unwrap();
    // 8: provider quota snapshot.
    store
        .record_quota_snapshot(&QuotaSnapshot {
            provider: "deepseek".into(),
            balance: Some(12.5),
            used_percent: None,
            window_label: None,
        })
        .unwrap()
        .expect("a measured snapshot writes a row");
    // 9: relayed Claude Code permission request, then allowed by a human.
    crate::record_permission_request(
        &store,
        "req-0001",
        "Bash",
        "Run the\ttests \"quietly\"",
        "cargo test -q",
    )
    .unwrap();
    crate::resolve_permission_request(&store, "req-0001", true).unwrap();
    // 10: sync rebase replay, written while the sync lock is held.
    {
        let _guard = crate::sync::SyncLockGuard::acquire(&data, "golden-audit").unwrap();
        store
            .record_audit_for_sync(
                Path::new("sync"),
                Path::new("src/main.rs"),
                "modified",
                r#"{"kind":"sync-rebase-replay"}"#,
                Some(&v1),
            )
            .unwrap();
    }
    // Status changes are outside the hash.
    store
        .set_audit_status(&quarantined.id, "quarantined")
        .unwrap();

    assert_eq!(store.verify_audit_chain().unwrap(), 10);
    let rows = read_rows(&data.join("hub.db"));
    assert_eq!(rows.len(), 10);
    Fresh {
        data_dir: data.to_string_lossy().into_owned(),
        _dir: dir,
        rows,
        content_inputs,
    }
}

/// Every stored column of every `audit_events` row, plus its rowid, in rowid order.
fn read_rows(db: &Path) -> Vec<Map<String, Value>> {
    let conn = Connection::open(db).expect("open hub.db");
    let mut stmt = conn
        .prepare("SELECT rowid AS rowid, * FROM audit_events ORDER BY rowid")
        .unwrap();
    let names: Vec<String> = stmt.column_names().map(|s| s.to_string()).collect();
    let rows = stmt
        .query_map([], |row| {
            let mut map = Map::new();
            for (i, name) in names.iter().enumerate() {
                let value = match row.get_ref(i)? {
                    ValueRef::Null => Value::Null,
                    ValueRef::Integer(n) => json!(n),
                    ValueRef::Real(f) => json!(f),
                    ValueRef::Text(t) => Value::String(String::from_utf8_lossy(t).into_owned()),
                    ValueRef::Blob(b) => panic!("unexpected blob in audit_events.{name}: {b:?}"),
                };
                map.insert(name.clone(), value);
            }
            Ok(map)
        })
        .unwrap();
    rows.collect::<Result<Vec<_>, _>>().unwrap()
}

/// The bytes `insert_audit_event` and `verify_audit_chain` hash into `event_hash`.
/// Mirrors their `serde_json::json!` object; serde_json sorts keys (no `preserve_order`).
fn canonical_bytes(row: &Map<String, Value>) -> Vec<u8> {
    let canonical = json!({
        "id": row["id"],
        "root_path": row["root_path"],
        "path": row["path"],
        "operation": row["operation"],
        "observed_at": row["observed_at"],
        "process_json": row["process_json"],
        "content_hash": row["content_hash"],
        "previous_hash": row["previous_hash"],
    });
    serde_json::to_vec(&canonical).unwrap()
}

fn chain_doc(fresh: &Fresh) -> Value {
    let events: Vec<Value> = fresh
        .rows
        .iter()
        .enumerate()
        .map(|(index, row)| {
            let bytes = canonical_bytes(row);
            let hash = sha256_hex(&bytes);
            assert_eq!(Value::String(hash.clone()), row["event_hash"]);
            let (input, source) = match row["content_hash"].as_str() {
                Some(content_hash) => {
                    let (input, source) = fresh
                        .content_inputs
                        .get(content_hash)
                        .expect("every content hash has a recorded input");
                    assert_eq!(sha256_hex(input.as_bytes()), content_hash);
                    (
                        Value::String(input.clone()),
                        Value::String(source.to_string()),
                    )
                }
                None => (Value::Null, Value::Null),
            };
            json!({
                "index": index,
                "columns": row,
                "event_hash_input_utf8": String::from_utf8(bytes).unwrap(),
                "content_hash_input_utf8": input,
                "content_hash_source": source,
            })
        })
        .collect();
    json!({
        "about": "Raw audit_events chain from one Rust run (not normalized). Each event_hash is sha256 (lowercase hex) of event_hash_input_utf8 encoded as UTF-8; see algorithm.md.",
        "hash": "sha256, lowercase hex",
        "genesis_previous_hash": null,
        "canonical_keys_in_order": CANONICAL_KEYS,
        "events": events,
    })
}

fn rows_of(doc: &Value) -> Vec<Map<String, Value>> {
    doc["events"]
        .as_array()
        .expect("events array")
        .iter()
        .map(|event| event["columns"].as_object().expect("columns").clone())
        .collect()
}

/// Re-validate a stored chain with the Rust hashing code.
fn validate_chain(doc: &Value) {
    assert_eq!(doc["genesis_previous_hash"], Value::Null);
    let events = doc["events"].as_array().expect("events array");
    assert!(events.len() >= 8, "the chain needs at least 8 events");
    let mut previous = Value::Null;
    let mut operations = std::collections::BTreeSet::new();
    for (index, event) in events.iter().enumerate() {
        let row = event["columns"].as_object().expect("columns");
        assert_eq!(event["index"], json!(index));
        assert_eq!(row["previous_hash"], previous, "link at event {index}");
        let bytes = canonical_bytes(row);
        let text = String::from_utf8(bytes.clone()).unwrap();
        assert_eq!(
            event["event_hash_input_utf8"].as_str(),
            Some(text.as_str()),
            "canonical bytes at event {index}"
        );
        assert!(text.starts_with("{\"content_hash\":"), "keys are sorted");
        assert_eq!(
            Value::String(sha256_hex(&bytes)),
            row["event_hash"],
            "event_hash at event {index}"
        );
        match row["content_hash"].as_str() {
            Some(content_hash) => {
                let input = event["content_hash_input_utf8"]
                    .as_str()
                    .expect("content hash input");
                assert_eq!(sha256_hex(input.as_bytes()), content_hash);
            }
            None => assert_eq!(event["content_hash_input_utf8"], Value::Null),
        }
        operations.insert(row["operation"].as_str().unwrap().to_string());
        previous = row["event_hash"].clone();
    }
    assert!(operations.len() >= 8, "events of at least 8 kinds");
    let rows = rows_of(doc);
    assert_eq!(rebuild_and_verify(&rows), Ok(rows.len()));
}

/// Load `rows` into a fresh hub.db and run `HubStore::verify_audit_chain` on it.
fn rebuild_and_verify(rows: &[Map<String, Value>]) -> Result<usize, String> {
    let dir = tempfile::tempdir().expect("tempdir");
    let data = dir.path().join("hub");
    let store = HubStore::open(&data).expect("open hub");
    let conn = Connection::open(data.join("hub.db")).expect("open hub.db");
    for row in rows {
        let names: Vec<&String> = row.keys().collect();
        let sql = format!(
            "INSERT INTO audit_events({}) VALUES ({})",
            names
                .iter()
                .map(|n| n.as_str())
                .collect::<Vec<_>>()
                .join(", "),
            (1..=names.len())
                .map(|i| format!("?{i}"))
                .collect::<Vec<_>>()
                .join(", ")
        );
        let values: Vec<SqlValue> = row
            .values()
            .map(|v| match v {
                Value::Null => SqlValue::Null,
                Value::String(s) => SqlValue::Text(s.clone()),
                Value::Number(n) => SqlValue::Integer(n.as_i64().expect("integer column")),
                other => panic!("unexpected column value {other}"),
            })
            .collect();
        conn.execute(&sql, rusqlite::params_from_iter(values))
            .expect("insert fixture row");
    }
    store.verify_audit_chain().map_err(|e| e.to_string())
}

fn verify_result(rows: &[Map<String, Value>]) -> Value {
    match rebuild_and_verify(rows) {
        Ok(count) => json!({ "ok": count }),
        Err(error) => json!({ "err": error }),
    }
}

/// Tampered variants of the stored chain and what `verify_audit_chain` says about each.
/// A pure function of `chain.json`, so the result is byte-stable.
fn tampered_doc(chain: &Value) -> Value {
    let rows = rows_of(chain);
    let target = rows
        .iter()
        .position(|row| row["operation"] == "quota.snapshot")
        .expect("quota row");
    assert!(target + 1 < rows.len(), "the edited row is not the last");
    let from = rows[target]["process_json"].as_str().unwrap().to_string();
    let to = from.replace("12.5", "99.5");
    assert_ne!(from, to);
    let mut cases = Vec::new();

    let mut edited = rows.clone();
    edited[target].insert("process_json".into(), Value::String(to.clone()));
    cases.push(json!({
        "name": "content_field_changed",
        "about": "One content column edited in place; its stored event_hash no longer matches.",
        "change": { "index": target, "column": "process_json", "from": from, "to": to },
        "rows": edited,
        "verify_audit_chain": verify_result(&edited),
    }));

    let mut rehashed = edited.clone();
    let new_hash = sha256_hex(&canonical_bytes(&rehashed[target]));
    rehashed[target].insert("event_hash".into(), Value::String(new_hash.clone()));
    cases.push(json!({
        "name": "content_changed_and_rehashed",
        "about": "Same edit with the edited row's event_hash recomputed; the next row's previous_hash still names the old hash.",
        "change": { "index": target, "column": "process_json", "from": from, "to": to, "new_event_hash": new_hash },
        "rows": rehashed,
        "verify_audit_chain": verify_result(&rehashed),
    }));

    let mut deleted = rows.clone();
    let removed = deleted.remove(3);
    cases.push(json!({
        "name": "row_deleted",
        "about": "Row at index 3 deleted; the following row's previous_hash points at it.",
        "change": { "index": 3, "deleted_id": removed["id"] },
        "rows": deleted,
        "verify_audit_chain": verify_result(&deleted),
    }));

    let mut restatused = rows.clone();
    for row in &mut restatused {
        row.insert("status".into(), Value::String("approved".into()));
    }
    cases.push(json!({
        "name": "status_only_changed",
        "about": "Every status set to approved; status is not hashed, so the chain still verifies.",
        "change": { "column": "status", "to": "approved" },
        "rows": restatused,
        "verify_audit_chain": verify_result(&restatused),
    }));

    json!({
        "about": "Tampered copies of chain.json and the Display text of HubStore::verify_audit_chain's result for each (ok = rows verified).",
        "cases": cases,
    })
}

/// A fresh run with ids, times, hashes and the temp data dir replaced by placeholders.
fn shape_doc(fresh: &Fresh) -> Value {
    let hash_index: HashMap<String, usize> = fresh
        .rows
        .iter()
        .enumerate()
        .map(|(i, row)| (row["event_hash"].as_str().unwrap().to_string(), i))
        .collect();
    let mut normalizer = Normalizer::new();
    normalizer.add_path(fresh.data_dir.clone(), "<data_dir>");
    let mut last_time = None;
    let events: Vec<Value> = fresh
        .rows
        .iter()
        .map(|row| {
            let mut row = row.clone();
            let at = chrono::DateTime::parse_from_rfc3339(row["observed_at"].as_str().unwrap())
                .expect("observed_at is RFC 3339");
            assert!(last_time.is_none_or(|last| last <= at), "times are ordered");
            last_time = Some(at);
            row.insert("observed_at".into(), json!("<observed_at>"));
            let own = hash_index[row["event_hash"].as_str().unwrap()];
            row.insert("event_hash".into(), json!(format!("<event_hash:{own}>")));
            if let Some(prev) = row["previous_hash"].as_str() {
                let at = hash_index[prev];
                row.insert("previous_hash".into(), json!(format!("<event_hash:{at}>")));
            }
            normalizer.normalize(Value::Object(row))
        })
        .collect();
    json!({
        "about": "Fresh-run audit chain with ids (<uuid:N>), times, hashes (<event_hash:i> = event i's hash) and the temp data dir (<data_dir>) replaced. content_hash values are sha256 of fixed synthetic bytes, so they stay raw.",
        "events": events,
    })
}

#[test]
fn audit_hash_chain() {
    let fresh = build_fresh_chain();
    // The fresh run must satisfy the same checks as the stored one.
    let fresh_doc = chain_doc(&fresh);
    validate_chain(&fresh_doc);

    let path = fixture_path(AREA, "chain.json");
    let rerecord = std::env::var(RERECORD_ENV)
        .map(|v| v == "1")
        .unwrap_or(false);
    if recording() && (!path.is_file() || rerecord) {
        let text = to_fixture_text(&fresh_doc);
        if let Ok(home) = std::env::var("HOME") {
            assert!(
                home.is_empty() || !text.contains(&home),
                "chain.json must not contain the home path"
            );
        }
        golden::record_bytes(AREA, "chain.json", text.as_bytes());
    }
    let stored: Value =
        serde_json::from_str(&std::fs::read_to_string(&path).unwrap_or_else(|_| {
            panic!(
                "missing {}; record it with CA_GOLDEN_RECORD=1",
                path.display()
            )
        }))
        .expect("chain.json is JSON");
    validate_chain(&stored);

    check_or_record(AREA, "tampered.json", &tampered_doc(&stored));
    check_or_record(AREA, "shape.json", &shape_doc(&fresh));
}
