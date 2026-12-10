//! Golden recorder, lane P1 unit `schema` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/schema/.
//!
//! * `tables.json`, `columns.json`, `virtual_tables.json`, `version.json` come from a fresh
//!   `HubStore::open` plus the one lazily created table, and are compared on every run.
//! * `seeded-hub.db` is a Rust-written database seeded through store methods. Its bytes
//!   hold random ids, clock times and audit hashes, so it is written only when it is
//!   missing (or when `CA_GOLDEN_RESEED=1` is set while recording) and is validated in
//!   check mode instead of byte-compared. `seeded-rows.json` is dumped from the stored
//!   file, so it stays byte-stable across runs.

use crate::golden::{self, Normalizer};
use crate::store::{HubStore, MemoryScope, MemoryTier, MessageKind, WorkflowStep};
use rusqlite::types::ValueRef;
use rusqlite::{Connection, OpenFlags};
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};
use tempfile::TempDir;

const AREA: &str = "schema";
/// The seeded DB is stored as `seeded-hub.db.part-NN` files plus this manifest: vec0
/// preallocates a whole vector chunk (1024 rows x 384 floats = 1.5 MiB) on the first
/// insert, so one file would break the 1 MB fixture limit.
const SEEDED_MANIFEST: &str = "seeded-hub.db.manifest.json";
const SEEDED_PART_PREFIX: &str = "seeded-hub.db.part-";
/// Largest part, in bytes (1 MB, decimal).
const PART_MAX: usize = 1_000_000;
/// Re-seed `seeded-hub.db` during a recording run even though it already exists.
const RESEED_ENV: &str = "CA_GOLDEN_RESEED";
/// `CREATE TABLE IF NOT EXISTS` statements in crates/hub/src (tests excluded).
const EXPECTED_PLAIN_TABLES: usize = 36;
/// Blobs up to this size are stored as hex in `seeded-rows.json`; larger ones by hash.
const INLINE_BLOB_MAX: usize = 2048;

/// Open a store the way the app does, then create the lazily created table too.
fn open_full_store(dir: &Path) -> HubStore {
    let store = HubStore::open(dir).expect("open hub store");
    // `harness_spend_keys` is created on first use, not by `migrate`.
    store
        .latest_absolute_spend_key("golden-schema")
        .expect("create harness_spend_keys");
    store
}

/// Plain connection to `hub.db`. sqlite-vec is a process-wide auto extension once
/// `HubStore::open` ran, so vec0 tables are readable here too.
fn raw_conn(db: &Path, read_only: bool) -> Connection {
    let flags = if read_only {
        OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NO_MUTEX
    } else {
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NO_MUTEX
    };
    Connection::open_with_flags(db, flags).expect("open hub.db")
}

fn value_ref_to_json(value: ValueRef<'_>) -> Value {
    match value {
        ValueRef::Null => Value::Null,
        ValueRef::Integer(i) => json!(i),
        ValueRef::Real(f) => json!(f),
        ValueRef::Text(t) => Value::String(String::from_utf8_lossy(t).into_owned()),
        ValueRef::Blob(b) => {
            if b.len() <= INLINE_BLOB_MAX {
                json!({ "blob_hex": hex(b) })
            } else {
                json!({ "blob_len": b.len(), "blob_sha256": hex(&Sha256::digest(b)) })
            }
        }
    }
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

/// Run a query and return each row as an object keyed by column name.
fn query_objects(conn: &Connection, sql: &str) -> Vec<Value> {
    let mut stmt = conn.prepare(sql).unwrap_or_else(|e| panic!("{sql}: {e}"));
    let names: Vec<String> = stmt.column_names().map(|s| s.to_string()).collect();
    let mut rows = stmt.query([]).unwrap();
    let mut out = Vec::new();
    while let Some(row) = rows.next().unwrap() {
        let mut obj = Map::new();
        for (i, name) in names.iter().enumerate() {
            obj.insert(name.clone(), value_ref_to_json(row.get_ref(i).unwrap()));
        }
        out.push(Value::Object(obj));
    }
    out
}

fn quote_ident(name: &str) -> String {
    format!("\"{}\"", name.replace('"', "\"\""))
}

fn master_rows(conn: &Connection) -> Vec<Value> {
    query_objects(
        conn,
        "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name",
    )
}

fn table_names(conn: &Connection) -> Vec<String> {
    let mut stmt = conn
        .prepare("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
        .unwrap();
    let names = stmt
        .query_map([], |r| r.get::<_, String>(0))
        .unwrap()
        .collect::<Result<Vec<_>, _>>()
        .unwrap();
    names
}

fn virtual_table_rows(conn: &Connection) -> Vec<(String, String)> {
    let mut stmt = conn
        .prepare(
            "SELECT name, sql FROM sqlite_master \
             WHERE type = 'table' AND sql LIKE 'CREATE VIRTUAL TABLE%' ORDER BY name",
        )
        .unwrap();
    let rows = stmt
        .query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))
        .unwrap()
        .collect::<Result<Vec<_>, _>>()
        .unwrap();
    rows
}

/// Shadow tables a virtual table module owns (`<vtab>_<suffix>`).
fn is_shadow_of(name: &str, vtabs: &[(String, String)]) -> bool {
    vtabs
        .iter()
        .any(|(v, _)| name != v && name.starts_with(&format!("{v}_")))
}

fn columns_fixture(conn: &Connection) -> Value {
    let mut tables = Map::new();
    for table in table_names(conn) {
        let q = quote_ident(&table);
        let indexes = query_objects(conn, &format!("PRAGMA index_list({q})"));
        let mut index_info = Map::new();
        let mut sorted_indexes = indexes.clone();
        sorted_indexes.sort_by_key(|i| i["name"].as_str().unwrap_or_default().to_string());
        for index in &sorted_indexes {
            let name = index["name"].as_str().unwrap().to_string();
            let cols = query_objects(conn, &format!("PRAGMA index_xinfo({})", quote_ident(&name)));
            index_info.insert(name, Value::Array(cols));
        }
        tables.insert(
            table.clone(),
            json!({
                "table_info": query_objects(conn, &format!("PRAGMA table_info({q})")),
                "table_xinfo": query_objects(conn, &format!("PRAGMA table_xinfo({q})")),
                "index_list": sorted_indexes,
                "index_xinfo": index_info,
                "foreign_key_list": query_objects(conn, &format!("PRAGMA foreign_key_list({q})")),
            }),
        );
    }
    Value::Object(tables)
}

fn scalar_i64(conn: &Connection, sql: &str) -> i64 {
    conn.query_row(sql, [], |r| r.get(0)).unwrap()
}

fn scalar_string(conn: &Connection, sql: &str) -> String {
    conn.query_row(sql, [], |r| r.get(0)).unwrap()
}

fn meta_rows(conn: &Connection) -> Vec<Value> {
    query_objects(conn, "SELECT key, value FROM meta ORDER BY key")
}

/// What `HubStore::open` does with an existing `meta.schema_version` value.
fn version_gate_case(stored: Option<&str>) -> Value {
    let dir = TempDir::new().unwrap();
    drop(HubStore::open(dir.path()).unwrap());
    let db = dir.path().join("hub.db");
    {
        let conn = raw_conn(&db, false);
        match stored {
            Some(v) => conn
                .execute(
                    "UPDATE meta SET value = ?1 WHERE key = 'schema_version'",
                    [v],
                )
                .unwrap(),
            None => conn
                .execute("DELETE FROM meta WHERE key = 'schema_version'", [])
                .unwrap(),
        };
    }
    let reopened = HubStore::open(dir.path());
    let (open_ok, error, after) = match reopened {
        Ok(store) => {
            let reported = store.hub_schema_version().ok();
            drop(store);
            let conn = raw_conn(&db, true);
            let after: Option<String> = conn
                .query_row(
                    "SELECT value FROM meta WHERE key = 'schema_version'",
                    [],
                    |r| r.get(0),
                )
                .ok();
            (
                true,
                Value::Null,
                json!({ "meta": after, "hub_schema_version": reported }),
            )
        }
        Err(e) => (false, json!(e.to_string()), Value::Null),
    };
    json!({
        "stored_before_open": stored,
        "open_ok": open_ok,
        "open_error": error,
        "after_open": after,
    })
}

#[test]
fn record_schema() {
    let dir = TempDir::new().unwrap();
    let store = open_full_store(dir.path());
    let schema_version = store.hub_schema_version().unwrap();
    drop(store);
    let conn = raw_conn(&dir.path().join("hub.db"), true);

    let master = master_rows(&conn);
    let vtabs = virtual_table_rows(&conn);
    let plain: Vec<String> = table_names(&conn)
        .into_iter()
        .filter(|t| {
            !t.starts_with("sqlite_")
                && !vtabs.iter().any(|(v, _)| v == t)
                && !is_shadow_of(t, &vtabs)
        })
        .collect();
    assert_eq!(
        plain.len(),
        EXPECTED_PLAIN_TABLES,
        "expected every CREATE TABLE IF NOT EXISTS table to exist: {plain:?}"
    );

    golden::check_or_record(
        AREA,
        "tables.json",
        &json!({
            "note": "sqlite_master of a fresh HubStore::open plus the lazily created \
                     harness_spend_keys, sorted by type, name",
            "plain_tables": plain,
            "sqlite_master": master,
        }),
    );
    golden::check_or_record(AREA, "columns.json", &columns_fixture(&conn));

    let virtual_tables: Vec<Value> = vtabs
        .iter()
        .map(|(name, sql)| {
            let module = sql
                .split_whitespace()
                .skip_while(|w| !w.eq_ignore_ascii_case("USING"))
                .nth(1)
                .map(|m| m.split('(').next().unwrap_or(m).to_string());
            let shadows: Vec<String> = table_names(&conn)
                .into_iter()
                .filter(|t| t != name && t.starts_with(&format!("{name}_")))
                .collect();
            json!({
                "name": name,
                "sql": sql,
                "module": module,
                "extension": if module.as_deref() == Some("vec0") { json!("sqlite-vec") } else { Value::Null },
                "shadow_tables": shadows,
            })
        })
        .collect();
    golden::check_or_record(
        AREA,
        "virtual_tables.json",
        &json!({
            "virtual_tables": virtual_tables,
            "sqlite_vec_version": scalar_string(&conn, "SELECT vec_version()"),
            "rust_crate": "sqlite-vec =0.1.8-alpha.1 (registered with sqlite3_auto_extension)",
        }),
    );

    golden::check_or_record(
        AREA,
        "version.json",
        &json!({
            "pragma_user_version": scalar_i64(&conn, "PRAGMA user_version"),
            "pragma_application_id": scalar_i64(&conn, "PRAGMA application_id"),
            "pragma_journal_mode": scalar_string(&conn, "PRAGMA journal_mode"),
            "pragma_foreign_keys_on_raw_connection": scalar_i64(&conn, "PRAGMA foreign_keys"),
            "sqlite_version": scalar_string(&conn, "SELECT sqlite_version()"),
            "meta": meta_rows(&conn),
            "hub_schema_version": schema_version,
            "note": "Recorded under cfg(test): meta.embedding_model is always the local model \
                     name there (production follows the embedding provider setting) and \
                     stored vectors come from the hash stand-in embedder, not MiniLM. \
                     journal_mode is the live store's (WAL). gate_on_open: open only \
                     raises an older or missing schema_version to the current one; a \
                     newer value is kept and a non-numeric value makes open fail.",
            "gate_on_open": [
                version_gate_case(None),
                version_gate_case(Some("1")),
                version_gate_case(Some("3")),
                version_gate_case(Some("99")),
                version_gate_case(Some("not-a-number")),
            ],
        }),
    );
}

fn step(agent: &str, instruction: &str) -> WorkflowStep {
    WorkflowStep {
        agent: agent.into(),
        role: None,
        instruction: instruction.into(),
        max_retries: 0,
        parallel_group: None,
        peer: None,
        branch: None,
        sub_task_id: None,
        handoff_metadata: None,
        context_filter: None,
    }
}

/// Seed a small hub through store methods and return its `hub.db` bytes.
fn build_seeded_db() -> Vec<u8> {
    let dir = TempDir::new().unwrap();
    let store = open_full_store(dir.path());
    let ws = "/work/golden-demo";

    store.register_agent("alpha", "Alpha Agent").unwrap();
    store.register_agent("beta", "Beta Agent").unwrap();
    store.save_workspace(None, "golden-demo", ws, None).unwrap();

    let m1 = store
        .write_memory(
            MemoryTier::Semantic,
            MemoryScope::Global,
            Some("alpha"),
            None,
            Some("Build command"),
            "Run cargo test before every commit.",
            &["build".to_string(), "testing".to_string()],
        )
        .unwrap();
    let m2 = store
        .write_memory(
            MemoryTier::Episodic,
            MemoryScope::Workspace,
            Some("beta"),
            Some(ws),
            Some("Flaky test"),
            "The schedule tick test was flaky once on a slow machine.",
            &["testing".to_string()],
        )
        .unwrap();
    let m3 = store
        .write_memory(
            MemoryTier::ShortTerm,
            MemoryScope::Global,
            None,
            None,
            None,
            "Short-term note about vector search.",
            &[],
        )
        .unwrap();
    store
        .link_memories(&m2.id, &m1.id, Some("builds_on"), "beta")
        .unwrap();
    store
        .link_memories(&m3.id, &m1.id, Some("cites"), "alpha")
        .unwrap();

    store
        .create_channel("golden-demo", Some("Seeded channel"))
        .unwrap();
    let direct = store
        .send_message(
            "alpha",
            "beta",
            MessageKind::Message,
            "Please review the seeded task.",
            Some("review request"),
            Some(ws),
            None,
        )
        .unwrap();
    store
        .send_message(
            "beta",
            "alpha",
            MessageKind::Message,
            "Hello channel.",
            Some("channel:golden-demo"),
            None,
            None,
        )
        .unwrap();
    store
        .request_wake("beta", Some("review"), Some(&direct.id), false)
        .unwrap();

    store
        .create_task(
            "Seeded task",
            Some(ws),
            &[step("alpha", "Write the plan"), step("beta", "Review it")],
        )
        .unwrap();

    store
        .record_audit_event(
            Path::new(ws),
            Path::new("/work/golden-demo/README.md"),
            "modify",
            r#"{"process":"editor"}"#,
            Some("0000000000000000000000000000000000000000000000000000000000000000"),
        )
        .unwrap();
    store
        .append_bus_entry(
            "alpha",
            Some("golden"),
            "Seeded bus entry.",
            Some("#1"),
            None,
        )
        .unwrap();
    store
        .record_settings_audit_event("appearance.theme", "global", "update")
        .unwrap();
    drop(store);

    let db = dir.path().join("hub.db");
    {
        // Fold the WAL back and store the file in rollback-journal mode so readers do
        // not need `-wal`/`-shm` sidecars next to it.
        let conn = raw_conn(&db, false);
        let mode: String = conn
            .query_row("PRAGMA journal_mode = DELETE", [], |r| r.get(0))
            .unwrap();
        assert_eq!(mode, "delete");
        conn.execute_batch("VACUUM").unwrap();
    }
    assert!(!dir.path().join("hub.db-wal").exists(), "WAL left behind");
    std::fs::read(&db).unwrap()
}

fn part_name(index: usize) -> String {
    format!("{SEEDED_PART_PREFIX}{index:02}")
}

/// Split the DB into parts and write them with a manifest, removing stale parts first.
fn store_seeded_parts(bytes: &[u8]) {
    let dir = golden::fixture_path(AREA, SEEDED_MANIFEST)
        .parent()
        .unwrap()
        .to_path_buf();
    if let Ok(entries) = std::fs::read_dir(&dir) {
        for entry in entries.flatten() {
            if entry
                .file_name()
                .to_string_lossy()
                .starts_with(SEEDED_PART_PREFIX)
            {
                std::fs::remove_file(entry.path()).unwrap();
            }
        }
    }
    let parts: Vec<Value> = bytes
        .chunks(PART_MAX)
        .enumerate()
        .map(|(i, chunk)| {
            golden::record_bytes(AREA, &part_name(i), chunk);
            json!({ "name": part_name(i), "len": chunk.len(), "sha256": hex(&Sha256::digest(chunk)) })
        })
        .collect();
    let manifest = json!({
        "note": "Concatenate the parts in order to get a Rust-written hub.db (rollback \
                 journal mode). Open a copy, never the parts in place.",
        "len": bytes.len(),
        "sha256": hex(&Sha256::digest(bytes)),
        "parts": parts,
    });
    golden::record_bytes(
        AREA,
        SEEDED_MANIFEST,
        golden::to_fixture_text(&manifest).as_bytes(),
    );
}

/// Reassemble the stored parts into `<tmp>/hub.db` so opening it never touches the repo.
fn copy_seeded_fixture(tmp: &Path) -> PathBuf {
    let manifest_path = golden::fixture_path(AREA, SEEDED_MANIFEST);
    let manifest: Value = serde_json::from_str(
        &std::fs::read_to_string(&manifest_path).unwrap_or_else(|_| {
            panic!(
                "missing golden fixture {}; record it with {}=1",
                manifest_path.display(),
                golden::RECORD_ENV
            )
        }),
    )
    .unwrap();
    let mut bytes = Vec::new();
    for part in manifest["parts"].as_array().unwrap() {
        let chunk =
            std::fs::read(golden::fixture_path(AREA, part["name"].as_str().unwrap())).unwrap();
        assert!(chunk.len() <= PART_MAX);
        assert_eq!(part["len"].as_u64().unwrap() as usize, chunk.len());
        bytes.extend_from_slice(&chunk);
    }
    assert_eq!(manifest["len"].as_u64().unwrap() as usize, bytes.len());
    assert_eq!(
        manifest["sha256"].as_str().unwrap(),
        hex(&Sha256::digest(&bytes)),
        "seeded-hub.db parts do not match their manifest"
    );
    let dst = tmp.join("hub.db");
    std::fs::write(&dst, bytes).unwrap();
    dst
}

fn seeded_rows(conn: &Connection) -> Value {
    let mut raw = Map::new();
    for table in table_names(conn) {
        let sql = format!("SELECT rowid AS _rowid, * FROM {}", quote_ident(&table));
        let rows = match conn.prepare(&sql) {
            Ok(_) => query_objects(conn, &sql),
            // WITHOUT ROWID tables have no rowid column.
            Err(_) => query_objects(conn, &format!("SELECT * FROM {}", quote_ident(&table))),
        };
        let mut rows = rows;
        rows.sort_by_key(|r| r.to_string());
        raw.insert(table, Value::Array(rows));
    }
    Normalizer::new().normalize(Value::Object(raw))
}

#[test]
fn record_seeded_hub() {
    let manifest = golden::fixture_path(AREA, SEEDED_MANIFEST);
    let reseed = std::env::var(RESEED_ENV).map(|v| v == "1").unwrap_or(false);
    if golden::recording() && (reseed || !manifest.is_file()) {
        store_seeded_parts(&build_seeded_db());
    }

    // The schema a fresh open produces today; registers sqlite-vec for this process.
    let fresh_dir = TempDir::new().unwrap();
    drop(open_full_store(fresh_dir.path()));
    let fresh_master = master_rows(&raw_conn(&fresh_dir.path().join("hub.db"), true));

    let tmp = TempDir::new().unwrap();
    let db = copy_seeded_fixture(tmp.path());
    {
        let conn = raw_conn(&db, true);
        assert_eq!(
            master_rows(&conn),
            fresh_master,
            "seeded-hub.db schema is stale; re-seed with {}=1 {}=1",
            golden::RECORD_ENV,
            RESEED_ENV
        );
        golden::check_or_record(AREA, "seeded-rows.json", &seeded_rows(&conn));
    }

    // Rust reads its own stored DB: read-only open, audit chain verifies.
    let store = HubStore::open_existing_read_only(tmp.path()).unwrap();
    let verified = store.verify_audit_chain().unwrap();
    assert!(
        verified >= 2,
        "expected seeded audit events, got {verified}"
    );
    assert!(store.list_agents().unwrap().iter().any(|a| a.id == "alpha"));
    drop(store);
    // A read-write open (migrations) on a second copy keeps the schema unchanged.
    let tmp2 = TempDir::new().unwrap();
    copy_seeded_fixture(tmp2.path());
    drop(open_full_store(tmp2.path()));
    assert_eq!(
        master_rows(&raw_conn(&tmp2.path().join("hub.db"), true)),
        fresh_master
    );
}
