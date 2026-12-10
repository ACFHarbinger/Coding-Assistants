//! Golden recorder, lane P1 unit `sync` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/sync/.
//!
//! * `snapshot_structure.json`: CAS1 framing and the manifest of a small seeded hub,
//!   with blob ids relabelled by plaintext path (the ciphertext uses a fresh nonce).
//! * `snapshot_*.cas1`, `snapshot_key.bin`, `snapshot_index.json`,
//!   `snapshot_manifest_plain.json`: one real encrypted replica, written once.
//!   Check mode decrypts it with the stored test key and compares plaintexts
//!   instead of comparing ciphertext bytes; re-recording keeps a bundle that
//!   still validates, so the bytes only change when the format does.
//! * `snapshot_import.json`: Rust `download_home` over the stored bundle.
//! * `drive_layout.json`: what `FsDrive` and `upload_home` write on disk.
//! * `merge_cases.json`: three-way `reconcile` cases.
//! * `tombstone_rules.json`: confirm-only delete, expiry and purge rules.
//! * `format.md` (hand-written): cipher, key, nonce and framing.

use crate::golden::{check_or_record, fixture_path, record_bytes, recording, Normalizer};
use crate::sync::merge::reconcile;
use crate::sync::snapshot::{download_home, upload_home};
use crate::sync::{
    confirm_delete, decrypt_object, device_prefix, expired_cleanup_candidates, list_tombstones,
    manifests_prefix, purge_expired, register, replica_prefix, write_limits, BlobId, CloudSyncKey,
    DeviceId, DeviceIdentity, DriveClient, FsDrive, Manifest, ObjectKind, SyncConfig, SyncLimits,
    Tombstone, DEFAULT_MAX_BYTES, DEFAULT_MAX_CONCURRENT, DEFAULT_RETENTION_DAYS,
};
use crate::HubStore;
use chrono::{DateTime, Duration, Utc};
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::Path;
use tempfile::tempdir;

const AREA: &str = "sync";

/// Synthetic test key: bytes 0x00..=0x1f. Never a real `cloud-sync.key`.
fn test_key_bytes() -> [u8; 32] {
    let mut key = [0u8; 32];
    for (i, byte) in key.iter_mut().enumerate() {
        *byte = i as u8;
    }
    key
}

/// Fixed device identity so the manifest `device_id` and trust folder are stable.
const DEVICE_A: &str = "a1a1a1a1-b2b2-4c3c-8d4d-e5e5e5e5e5e5";
const DEVICE_CREATED: &str = "2026-01-01T00:00:00+00:00";

/// Files of the seeded hub home that the snapshot must carry.
const UPLOADED: &[(&str, &[u8])] = &[
    ("attachments/readme.txt", b"synthetic attachment\n"),
    (
        "journals/claude.md",
        b"# claude\n<!--ENC-->gAAAAABsyntheticfernetblock==\nplain line\n",
    ),
    ("markdown/export.md", b"# export\n- item one\n"),
    ("notes/today.txt", b"shared durable note\n"),
];

/// Files of the seeded hub home that the snapshot must leave out.
const LEFT_OUT: &[(&str, &[u8])] = &[
    ("cache/blob.bin", b"cache bytes"),
    ("hub.db-shm", b"synthetic shm"),
    ("hub.db-wal", b"synthetic wal"),
    ("keys/journals/claude.key", b"synthetic-journal-key"),
    ("settings.toml", b"[synthetic]\n"),
    ("sync/notes.txt", b"sync-local only"),
    ("tmp/scratch.txt", b"tmp"),
    ("wake/state.json", b"{}"),
];

fn sha256_hex(bytes: &[u8]) -> String {
    Sha256::digest(bytes)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn write(root: &Path, rel: &str, bytes: &[u8]) {
    let path = root.join(rel);
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).unwrap();
    }
    fs::write(path, bytes).unwrap();
}

/// Every regular file under `root`, keyed by `/`-separated relative path.
fn tree(root: &Path) -> BTreeMap<String, Vec<u8>> {
    fn walk(root: &Path, dir: &Path, out: &mut BTreeMap<String, Vec<u8>>) {
        let Ok(entries) = fs::read_dir(dir) else {
            return;
        };
        for entry in entries.flatten() {
            let path = entry.path();
            if path.is_dir() {
                walk(root, &path, out);
            } else if path.is_file() {
                let rel = path
                    .strip_prefix(root)
                    .unwrap()
                    .to_string_lossy()
                    .replace('\\', "/");
                out.insert(rel, fs::read(&path).unwrap());
            }
        }
    }
    let mut out = BTreeMap::new();
    walk(root, root, &mut out);
    out
}

/// UTF-8 text as a string; anything else as `{"hex": ...}`.
fn content(bytes: &[u8]) -> Value {
    match std::str::from_utf8(bytes) {
        Ok(text) => Value::String(text.to_string()),
        Err(_) => json!({ "hex": hex(bytes) }),
    }
}

fn is_rfc3339(text: &str) -> bool {
    DateTime::parse_from_rfc3339(text.trim()).is_ok()
}

/// `sync/device.json` as `trust::ensure_local_device` writes it, with a fixed id.
fn seed_device(home: &Path) {
    let identity = DeviceIdentity {
        id: DeviceId::parse(DEVICE_A).unwrap(),
        created_at: DEVICE_CREATED.into(),
    };
    write(
        home,
        "sync/device.json",
        &serde_json::to_vec(&identity).unwrap(),
    );
}

fn test_key(home: &Path) -> CloudSyncKey {
    CloudSyncKey::import(home, &test_key_bytes()).unwrap()
}

/// Seeded hub home: a real empty `hub.db` plus [`UPLOADED`] and [`LEFT_OUT`].
fn seed_hub(home: &Path) -> CloudSyncKey {
    let key = test_key(home);
    seed_device(home);
    drop(HubStore::open(home).unwrap());
    for (rel, bytes) in UPLOADED.iter().chain(LEFT_OUT) {
        write(home, rel, bytes);
    }
    key
}

// --------------------------------------------------------------------------------------
// (1) snapshot / pack format
// --------------------------------------------------------------------------------------

/// A decrypted replica: manifest plus each object's ciphertext and plaintext.
struct Replica {
    manifest_id: BlobId,
    manifest_cipher: Vec<u8>,
    manifest_plain: Vec<u8>,
    manifest: Manifest,
    /// relative_path -> (blob id, ciphertext, plaintext)
    objects: BTreeMap<String, (BlobId, Vec<u8>, Vec<u8>)>,
}

fn read_replica(drive: &impl DriveClient, key: &CloudSyncKey) -> Replica {
    let mut manifest = None;
    for object in drive.list(&replica_prefix()).unwrap() {
        let sealed = drive.get(&object.blob_id).unwrap();
        if let Ok((ObjectKind::Manifest, plain)) = decrypt_object(key, &sealed) {
            assert!(manifest.is_none(), "one manifest per replica");
            manifest = Some((object.blob_id, sealed, plain));
        }
    }
    let (manifest_id, manifest_cipher, manifest_plain) = manifest.expect("replica manifest");
    let manifest: Manifest = serde_json::from_slice(&manifest_plain).unwrap();
    let mut objects = BTreeMap::new();
    for entry in &manifest.entries {
        let sealed = drive.get(&entry.blob_id).unwrap();
        let (_, plain) = decrypt_object(key, &sealed).unwrap();
        objects.insert(
            entry.relative_path.clone(),
            (entry.blob_id.clone(), sealed, plain),
        );
    }
    Replica {
        manifest_id,
        manifest_cipher,
        manifest_plain,
        manifest,
        objects,
    }
}

/// Blob id -> `<blob:relative_path>` (`<blob:manifest>` for the manifest).
fn blob_labels(replica: &Replica) -> BTreeMap<String, String> {
    let mut labels = BTreeMap::new();
    labels.insert(
        replica.manifest_id.as_str().to_string(),
        "<blob:manifest>".to_string(),
    );
    for (rel, (id, _, _)) in &replica.objects {
        labels.insert(id.as_str().to_string(), format!("<blob:{rel}>"));
    }
    labels
}

fn relabel(text: &str, labels: &BTreeMap<String, String>) -> String {
    let mut out = text.to_string();
    for (id, label) in labels {
        out = out.replace(id.as_str(), label);
    }
    out
}

fn relabel_value(value: Value, labels: &BTreeMap<String, String>) -> Value {
    match value {
        Value::String(s) => Value::String(relabel(&s, labels)),
        Value::Array(items) => Value::Array(
            items
                .into_iter()
                .map(|v| relabel_value(v, labels))
                .collect(),
        ),
        Value::Object(map) => Value::Object(
            map.into_iter()
                .map(|(k, v)| (relabel(&k, labels), relabel_value(v, labels)))
                .collect(),
        ),
        other => other,
    }
}

fn header_json(sealed: &[u8], plain: &[u8]) -> Value {
    json!({
        "magic": String::from_utf8_lossy(&sealed[..4]),
        "version": sealed[4],
        "kind_byte": sealed[5],
        "nonce_len": 12,
        "header_len": 18,
        "aad_hex_is_first_6_bytes": hex(&sealed[..6]),
        "ciphertext_len": sealed.len(),
        "plaintext_len": plain.len(),
        "overhead": sealed.len() - plain.len(),
    })
}

fn snapshot_file_name(rel: &str) -> String {
    format!("snapshot_obj_{}.cas1", rel.replace('/', "__"))
}

/// Stored bundle files: (fixture name, bytes).
fn bundle_files(replica: &Replica) -> Vec<(String, Vec<u8>)> {
    let mut files = vec![
        ("snapshot_key.bin".to_string(), test_key_bytes().to_vec()),
        (
            "snapshot_obj_manifest.cas1".to_string(),
            replica.manifest_cipher.clone(),
        ),
        (
            "snapshot_manifest_plain.json".to_string(),
            replica.manifest_plain.clone(),
        ),
    ];
    let mut index = Map::new();
    index.insert(
        replica.manifest_id.as_str().to_string(),
        json!({ "file": "snapshot_obj_manifest.cas1", "kind": "manifest" }),
    );
    for (rel, (id, sealed, _)) in &replica.objects {
        let name = snapshot_file_name(rel);
        index.insert(
            id.as_str().to_string(),
            json!({ "file": name, "relative_path": rel }),
        );
        files.push((name, sealed.clone()));
    }
    let mut index_text = serde_json::to_string_pretty(&Value::Object(index)).unwrap();
    index_text.push('\n');
    files.push(("snapshot_index.json".to_string(), index_text.into_bytes()));
    files
}

/// Validate the stored bundle. Ciphertexts are never compared to a fresh run.
fn validate_bundle() -> Result<(), String> {
    let read = |name: &str| fs::read(fixture_path(AREA, name)).map_err(|e| format!("{name}: {e}"));
    let key_bytes = read("snapshot_key.bin")?;
    if key_bytes != test_key_bytes() {
        return Err("stored key is not the synthetic test key".into());
    }
    let home = tempdir().unwrap();
    let key = CloudSyncKey::import(home.path(), &key_bytes).map_err(|e| e.to_string())?;
    let index: Value =
        serde_json::from_slice(&read("snapshot_index.json")?).map_err(|e| e.to_string())?;
    let manifest_cipher = read("snapshot_obj_manifest.cas1")?;
    let (kind, manifest_plain) =
        decrypt_object(&key, &manifest_cipher).map_err(|e| e.to_string())?;
    if kind != ObjectKind::Manifest {
        return Err("manifest object kind".into());
    }
    if manifest_plain != read("snapshot_manifest_plain.json")? {
        return Err("manifest plaintext differs from snapshot_manifest_plain.json".into());
    }
    if index[sha256_hex(&manifest_cipher)]["kind"] != "manifest" {
        return Err("index does not name the manifest by sha256(ciphertext)".into());
    }
    let manifest: Manifest = serde_json::from_slice(&manifest_plain).map_err(|e| e.to_string())?;
    if manifest.device_id.as_str() != DEVICE_A || manifest.format_version != 1 {
        return Err("manifest header".into());
    }
    let expected: BTreeMap<&str, &[u8]> = UPLOADED.iter().copied().collect();
    let mut paths = BTreeSet::new();
    for entry in &manifest.entries {
        let name = snapshot_file_name(&entry.relative_path);
        if index[entry.blob_id.as_str()]["file"] != name.as_str() {
            return Err(format!("index entry for {}", entry.relative_path));
        }
        let sealed = read(&name)?;
        if sha256_hex(&sealed) != entry.blob_id.as_str() {
            return Err(format!("blob id of {}", entry.relative_path));
        }
        let (kind, plain) = decrypt_object(&key, &sealed).map_err(|e| e.to_string())?;
        if kind != entry.kind
            || sha256_hex(&plain) != entry.content_hash
            || plain.len() as u64 != entry.size
        {
            return Err(format!("entry check of {}", entry.relative_path));
        }
        match expected.get(entry.relative_path.as_str()) {
            Some(want) if plain != *want => {
                return Err(format!("plaintext of {}", entry.relative_path))
            }
            None if entry.relative_path != "hub.db" => {
                return Err(format!("unexpected entry {}", entry.relative_path))
            }
            None if !plain.starts_with(b"SQLite format 3\0") => {
                return Err("hub.db is not SQLite".into())
            }
            None if [b"/home/".as_slice(), b"/Users/", b"/tmp/"]
                .iter()
                .any(|needle| plain.windows(needle.len()).any(|w| w == *needle)) =>
            {
                return Err("hub.db fixture holds a machine path".into())
            }
            _ => {}
        }
        paths.insert(entry.relative_path.clone());
    }
    let mut want_paths: BTreeSet<String> = expected.keys().map(|s| s.to_string()).collect();
    want_paths.insert("hub.db".into());
    if paths != want_paths {
        return Err(format!("manifest paths {paths:?}"));
    }
    Ok(())
}

#[test]
fn snapshot_format() {
    let root = tempdir().unwrap();
    let home = root.path().join("home");
    let key = seed_hub(&home);
    let config = SyncConfig::v1_defaults();
    let mut drive = FsDrive::open(root.path().join("remote")).unwrap();
    let result = upload_home(&home, &key, &mut drive, &config, 3).unwrap();
    let replica = read_replica(&drive, &key);
    let labels = blob_labels(&replica);

    // Structure (deterministic): framing per object and the relabelled manifest.
    let mut objects = Map::new();
    objects.insert(
        "<blob:manifest>".into(),
        header_json(&replica.manifest_cipher, &replica.manifest_plain),
    );
    for (rel, (id, sealed, plain)) in &replica.objects {
        let mut header = header_json(sealed, plain);
        header["blob_id_is_sha256_of_ciphertext"] = json!(sha256_hex(sealed) == id.as_str());
        if rel == "hub.db" {
            header["ciphertext_len"] = json!("<volatile>");
            header["plaintext_len"] = json!("<volatile>");
            header["plaintext_prefix"] = json!(String::from_utf8_lossy(&plain[..16]));
        }
        objects.insert(format!("<blob:{rel}>"), header);
    }
    let mut manifest = relabel_value(serde_json::to_value(&replica.manifest).unwrap(), &labels);
    for entry in manifest["entries"].as_array_mut().unwrap() {
        if entry["relative_path"] == "hub.db" {
            entry["content_hash"] = json!("<volatile>");
            entry["size"] = json!("<volatile>");
        }
    }
    let manifest_field_order: Vec<String> = {
        let text = String::from_utf8(replica.manifest_plain.clone()).unwrap();
        ["format_version", "device_id", "schema_version", "entries"]
            .iter()
            .map(|k| (text.find(&format!("\"{k}\"")).unwrap(), k.to_string()))
            .collect::<BTreeMap<_, _>>()
            .into_values()
            .collect()
    };
    let uploaded: BTreeSet<&str> = replica.objects.keys().map(String::as_str).collect();
    let left_out: Vec<&str> = LEFT_OUT
        .iter()
        .map(|(rel, _)| *rel)
        .filter(|rel| !uploaded.contains(rel))
        .collect();
    check_or_record(
        AREA,
        "snapshot_structure.json",
        &json!({
            "seed": {
                "uploaded": UPLOADED.iter().map(|(r, b)| (r.to_string(), content(b))).collect::<Map<_, _>>(),
                "left_out": LEFT_OUT.iter().map(|(r, b)| (r.to_string(), content(b))).collect::<Map<_, _>>(),
                "hub_db": "real empty HubStore::open database (volatile bytes)",
                "key": "keys/cloud-sync.key = bytes 0x00..0x1f (synthetic)",
                "device_id": DEVICE_A,
                "schema": 3,
            },
            "upload_result": serde_json::to_value(&result).unwrap(),
            "objects": objects,
            "manifest": manifest,
            "manifest_json_field_order": manifest_field_order,
            "manifest_json_is_compact": !replica.manifest_plain.contains(&b'\n'),
            "left_out": left_out,
            "object_kind_bytes": { "blob": 0, "manifest": 1, "snapshot": 2 },
        }),
    );

    // Raw bundle, written once: kept while it still validates.
    if recording() && validate_bundle().is_err() {
        for (name, bytes) in bundle_files(&replica) {
            record_bytes(AREA, &name, &bytes);
        }
    }
    validate_bundle().unwrap();
    snapshot_import_from_fixture();
}

/// Rust reads the stored bundle back: a second device restores it into staging.
/// Runs inside [`snapshot_format`] so it never races a bundle rewrite.
fn snapshot_import_from_fixture() {
    let root = tempdir().unwrap();
    let home = root.path().join("b");
    let key = test_key(&home);
    register(&home, DeviceId::parse(DEVICE_A).unwrap()).unwrap();
    let mut drive = FsDrive::open(root.path().join("remote")).unwrap();
    let index: Value =
        serde_json::from_slice(&fs::read(fixture_path(AREA, "snapshot_index.json")).unwrap())
            .unwrap();
    for (id, row) in index.as_object().unwrap() {
        let bytes = fs::read(fixture_path(AREA, row["file"].as_str().unwrap())).unwrap();
        drive
            .put_if_unmodified(&replica_prefix(), &BlobId::parse(id).unwrap(), &bytes, None)
            .unwrap();
    }
    let result = download_home(&home, &key, &drive, &SyncConfig::v1_defaults()).unwrap();
    let labels: BTreeMap<String, String> = index
        .as_object()
        .unwrap()
        .iter()
        .map(|(id, row)| {
            let label = row["relative_path"].as_str().unwrap_or("manifest");
            (id.clone(), format!("<blob:{label}>"))
        })
        .collect();

    let mut n = Normalizer::new();
    n.add_path(root.path().to_string_lossy().into_owned(), "<tmp>");
    let files = home_files(&home, &labels);
    for (rel, want) in UPLOADED {
        assert_eq!(
            fs::read(home.join("sync/staging/restore").join(rel)).unwrap(),
            *want
        );
    }
    let value = relabel_value(
        json!({
            "download_result": serde_json::to_value(&result).unwrap(),
            "home_after": files,
        }),
        &labels,
    );
    check_or_record(AREA, "snapshot_import.json", &n.normalize(value));
}

// --------------------------------------------------------------------------------------
// (2) on-drive layout
// --------------------------------------------------------------------------------------

fn layout_of(remote: &Path, labels: &BTreeMap<String, String>) -> Value {
    let mut out = Map::new();
    for (rel, bytes) in tree(remote) {
        let name = relabel(&rel, labels);
        let value = if let Some(blob) = rel.strip_suffix(".etag") {
            let id = blob.rsplit('/').next().unwrap();
            json!({ "etag_equals_blob_id": bytes == id.as_bytes() })
        } else {
            let id = rel.rsplit('/').next().unwrap();
            json!({ "name_is_sha256_of_bytes": sha256_hex(&bytes) == id, "starts_with": String::from_utf8_lossy(&bytes[..4]) })
        };
        out.insert(name, value);
    }
    Value::Object(out)
}

/// Field names of a top-level JSON object, in the order they appear in `text`.
fn field_order(text: &str, value: &Value) -> Vec<String> {
    let Some(map) = value.as_object() else {
        return Vec::new();
    };
    map.keys()
        .filter_map(|k| text.find(&format!("\"{k}\"")).map(|at| (at, k.clone())))
        .collect::<BTreeMap<_, _>>()
        .into_values()
        .collect()
}

/// One home file as fixture data: SQLite and keys are masked, JSON files are parsed
/// (with their serialized field order and compactness) and blob ids relabelled.
fn file_value(rel: &str, bytes: &[u8], labels: &BTreeMap<String, String>) -> Value {
    if bytes.starts_with(b"SQLite format 3\0") {
        json!("<sqlite hub.db>")
    } else if rel.starts_with("keys/") {
        json!("<key>")
    } else {
        match serde_json::from_slice::<Value>(bytes) {
            Ok(v) if rel.ends_with(".json") => {
                let text = String::from_utf8_lossy(bytes);
                json!({
                    "json": relabel_value(v.clone(), labels),
                    "field_order": field_order(&text, &v),
                    "compact": !text.contains('\n'),
                })
            }
            _ => relabel_value(content(bytes), labels),
        }
    }
}

fn home_files(home: &Path, labels: &BTreeMap<String, String>) -> Value {
    Value::Object(
        tree(home)
            .into_iter()
            .map(|(rel, bytes)| {
                let value = file_value(&rel, &bytes, labels);
                (rel, value)
            })
            .collect(),
    )
}

#[test]
fn drive_layout() {
    let root = tempdir().unwrap();
    let home = root.path().join("home");
    let remote = root.path().join("remote");
    let key = seed_hub(&home);
    let config = SyncConfig::v1_defaults();
    let mut drive = FsDrive::open(&remote).unwrap();
    upload_home(&home, &key, &mut drive, &config, 3).unwrap();
    let first = read_replica(&drive, &key);
    let mut labels = blob_labels(&first);
    let remote_after_upload = layout_of(&remote, &labels);
    let home_after_upload = home_files(&home, &labels);

    // Second upload after an edit: stale blobs are pruned, new ones labelled `v2`.
    write(&home, "journals/claude.md", b"# claude\nedited\n");
    upload_home(&home, &key, &mut drive, &config, 3).unwrap();
    let second = read_replica(&drive, &key);
    for (id, label) in blob_labels(&second) {
        labels
            .entry(id)
            .or_insert_with(|| label.replace("<blob:", "<blob:v2:"));
    }
    let remote_after_second = layout_of(&remote, &labels);

    // Quota stop: max_objects = 1 keeps resume.json and writes no manifest.
    let quota_home = root.path().join("quota");
    let quota_remote = root.path().join("quota-remote");
    let qkey = test_key(&quota_home);
    seed_device(&quota_home);
    for (rel, bytes) in UPLOADED {
        write(&quota_home, rel, bytes);
    }
    write_limits(
        &quota_home,
        &SyncLimits {
            max_objects: 1,
            max_bytes: DEFAULT_MAX_BYTES,
            max_concurrent: DEFAULT_MAX_CONCURRENT,
        },
    )
    .unwrap();
    let mut qdrive = FsDrive::open(&quota_remote).unwrap();
    let quota_result = upload_home(&quota_home, &qkey, &mut qdrive, &config, 3).unwrap();
    let mut qlabels = BTreeMap::new();
    for object in qdrive.list(&replica_prefix()).unwrap() {
        let (_, plain) = decrypt_object(&qkey, &qdrive.get(&object.blob_id).unwrap()).unwrap();
        let rel = UPLOADED.iter().find(|(_, b)| *b == plain).unwrap().0;
        qlabels.insert(object.blob_id.as_str().to_string(), format!("<blob:{rel}>"));
    }

    let mut prefixes = Map::new();
    for id in [DEVICE_A, "00000000-0000-4000-8000-000000000000"] {
        let device = DeviceId::parse(id).unwrap();
        prefixes.insert(
            id.to_string(),
            json!({
                "remote_folder_name": device.remote_folder_name(),
                "device_prefix": device_prefix(&device).unwrap().as_str(),
            }),
        );
    }

    let mut n = Normalizer::new();
    n.add_path(root.path().to_string_lossy().into_owned(), "<tmp>");
    let value = json!({
        "prefixes": {
            "replica": replica_prefix().as_str(),
            "manifests": manifests_prefix().as_str(),
            "devices": prefixes,
        },
        "remote_after_upload": n.normalize(remote_after_upload),
        "home_after_upload": n.normalize(home_after_upload),
        "remote_after_edit_and_second_upload": n.normalize(remote_after_second),
        "quota_stop": n.normalize(json!({
            "result": serde_json::to_value(&quota_result).unwrap(),
            "remote": layout_of(&quota_remote, &qlabels),
            "home": home_files(&quota_home, &qlabels),
        })),
    });
    check_or_record(AREA, "drive_layout.json", &value);
}

// --------------------------------------------------------------------------------------
// (3) three-way merge cases
// --------------------------------------------------------------------------------------

type Side = &'static [(&'static str, &'static [u8])];

struct MergeCase {
    name: &'static str,
    note: &'static str,
    base: Side,
    local: Side,
    remote: Side,
}

const ENC: &[u8] = b"# base\n<!--ENC-->gAAAAABx\n";

fn merge_cases() -> Vec<MergeCase> {
    vec![
        MergeCase {
            name: "unchanged_everywhere",
            note: "local == remote keeps local",
            base: &[("markdown/a.md", b"same")],
            local: &[("markdown/a.md", b"same")],
            remote: &[("markdown/a.md", b"same")],
        },
        MergeCase {
            name: "remote_only_edit_applies",
            note: "local == base, remote changed: copy remote",
            base: &[("notes/a.txt", b"v1")],
            local: &[("notes/a.txt", b"v1")],
            remote: &[("notes/a.txt", b"v2")],
        },
        MergeCase {
            name: "local_only_edit_kept",
            note: "remote == base, local changed: keep local",
            base: &[("notes/a.txt", b"v1")],
            local: &[("notes/a.txt", b"v2-local")],
            remote: &[("notes/a.txt", b"v1")],
        },
        MergeCase {
            name: "same_path_edit_conflict",
            note: "both changed a non-journal, non-markdown path",
            base: &[("attachments/x.txt", b"base")],
            local: &[("attachments/x.txt", b"edit-a")],
            remote: &[("attachments/x.txt", b"edit-b")],
        },
        MergeCase {
            name: "journal_append_merge",
            note: "both appended to the shared ancestor: local tail then remote tail",
            base: &[("journals/claude.md", ENC)],
            local: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABx\nA\n")],
            remote: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABx\nB\n")],
        },
        MergeCase {
            name: "journal_same_append_both_sides",
            note: "identical tails: local == remote, keep",
            base: &[("journals/claude.md", ENC)],
            local: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABx\nsame\n")],
            remote: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABx\nsame\n")],
        },
        MergeCase {
            name: "journal_rewrite_conflict",
            note: "existing merge test: local rewrote the ENC block",
            base: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABold\n")],
            local: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABnew\nA\n")],
            remote: &[("journals/claude.md", b"# base\n<!--ENC-->gAAAAABold\nB\n")],
        },
        MergeCase {
            name: "markdown_rewrite_is_journal_rewrite",
            note: "existing merge test: markdown is append-merged, so a rewrite is journal-rewrite",
            base: &[("markdown/note.md", b"base")],
            local: &[("markdown/note.md", b"edit-a")],
            remote: &[("markdown/note.md", b"edit-b")],
        },
        MergeCase {
            name: "markdown_append_merge",
            note: "markdown exports append-merge like journals",
            base: &[("markdown/log.md", b"line 1\n")],
            local: &[("markdown/log.md", b"line 1\nlocal 2\n")],
            remote: &[("markdown/log.md", b"line 1\nremote 2\n")],
        },
        MergeCase {
            name: "remote_new_file_applies",
            note: "absent in base and local: copy remote",
            base: &[],
            local: &[],
            remote: &[("markdown/only-b.md", b"from-b")],
        },
        MergeCase {
            name: "local_new_file_kept",
            note: "absent in base and remote: keep local",
            base: &[],
            local: &[("markdown/only-a.md", b"from-a")],
            remote: &[],
        },
        MergeCase {
            name: "both_new_different_keeps_local",
            note: "no base and both sides differ: silently keeps local, no conflict",
            base: &[],
            local: &[("notes/new.txt", b"local")],
            remote: &[("notes/new.txt", b"remote")],
        },
        MergeCase {
            name: "remote_deleted_unchanged_local",
            note: "base present, remote missing: delete-confirm even if local == base",
            base: &[("markdown/gone.md", b"G")],
            local: &[("markdown/gone.md", b"G")],
            remote: &[],
        },
        MergeCase {
            name: "local_deleted_remote_present",
            note: "base present, local missing: delete-confirm, nothing written",
            base: &[("markdown/gone.md", b"G")],
            local: &[],
            remote: &[("markdown/gone.md", b"G")],
        },
        MergeCase {
            name: "remote_deleted_local_edited",
            note: "delete vs edit: delete-confirm",
            base: &[("notes/e.txt", b"v1")],
            local: &[("notes/e.txt", b"v2")],
            remote: &[],
        },
        MergeCase {
            name: "both_deleted",
            note: "local == remote (both missing): keep",
            base: &[("notes/d.txt", b"v1")],
            local: &[],
            remote: &[],
        },
        MergeCase {
            name: "hub_db_divergence",
            note: "live hub.db is never replaced; divergence is staged",
            base: &[("hub.db", b"db0")],
            local: &[("hub.db", b"db-a")],
            remote: &[("hub.db", b"db-b")],
        },
        MergeCase {
            name: "hub_db_remote_missing",
            note: "remote has no hub.db: keep",
            base: &[("hub.db", b"db0")],
            local: &[("hub.db", b"db-a")],
            remote: &[],
        },
        MergeCase {
            name: "hub_db_local_missing",
            note: "local has no hub.db but remote does: conflict, nothing written",
            base: &[],
            local: &[],
            remote: &[("hub.db", b"db-b")],
        },
        MergeCase {
            name: "local_only_categories_ignored",
            note: "keys/, sync/, settings.toml, cache/ and hub.db-wal never merge",
            base: &[],
            local: &[("keys/cloud-sync.key", b"secret-key")],
            remote: &[
                ("keys/cloud-sync.key", b"other-key"),
                ("keys/journals/claude.key", b"jk"),
                ("sync/trust.json", b"{}"),
                ("settings.toml", b"x=1"),
                ("cache/c.bin", b"c"),
                ("hub.db-wal", b"wal"),
            ],
        },
        MergeCase {
            name: "existing_two_devices_ahead",
            note:
                "inputs of merge.rs two_devices_ahead_merge_independent_paths_and_journal_appends",
            base: &[
                ("journals/claude.md", ENC),
                ("markdown/shared.md", b"same"),
                ("hub.db", b"db0"),
            ],
            local: &[
                ("journals/claude.md", b"# base\n<!--ENC-->gAAAAABx\nA\n"),
                ("markdown/shared.md", b"same"),
                ("markdown/only-a.md", b"from-a"),
                ("hub.db", b"db-a"),
                ("keys/cloud-sync.key", b"secret-key"),
            ],
            remote: &[
                ("journals/claude.md", b"# base\n<!--ENC-->gAAAAABx\nB\n"),
                ("markdown/shared.md", b"same"),
                ("markdown/only-b.md", b"from-b"),
                ("hub.db", b"db-b"),
            ],
        },
    ]
}

fn side_json(side: Side) -> Value {
    Value::Object(
        side.iter()
            .map(|(rel, bytes)| (rel.to_string(), content(bytes)))
            .collect(),
    )
}

/// Local tree split into live files and staged conflicts.
fn local_after(local: &Path) -> (Value, Value) {
    let mut live = Map::new();
    let mut conflicts: BTreeMap<String, Map<String, Value>> = BTreeMap::new();
    for (rel, bytes) in tree(local) {
        if let Some(rest) = rel.strip_prefix("sync/conflicts/") {
            let (slug, file) = rest.split_once('/').unwrap();
            let value = if file == "created_at.txt" {
                assert!(is_rfc3339(&String::from_utf8_lossy(&bytes)));
                json!("<rfc3339 now>")
            } else {
                content(&bytes)
            };
            conflicts
                .entry(slug.to_string())
                .or_default()
                .insert(file.to_string(), value);
        } else {
            live.insert(rel, content(&bytes));
        }
    }
    let conflicts = conflicts
        .into_iter()
        .map(|(k, v)| (k, Value::Object(v)))
        .collect();
    (Value::Object(live), Value::Object(conflicts))
}

#[test]
fn merge_cases_three_way() {
    let mut cases = Vec::new();
    for case in merge_cases() {
        let root = tempdir().unwrap();
        let (base, local, remote) = (
            root.path().join("base"),
            root.path().join("local"),
            root.path().join("remote"),
        );
        for (dir, side) in [
            (&base, case.base),
            (&local, case.local),
            (&remote, case.remote),
        ] {
            fs::create_dir_all(dir).unwrap();
            for (rel, bytes) in side {
                write(dir, rel, bytes);
            }
        }
        let result = reconcile(&local, &base, &remote).unwrap();
        let (live, conflicts) = local_after(&local);
        cases.push(json!({
            "name": case.name,
            "note": case.note,
            "base": side_json(case.base),
            "local": side_json(case.local),
            "remote": side_json(case.remote),
            "result": serde_json::to_value(&result).unwrap(),
            "local_after": live,
            "conflicts": conflicts,
        }));
    }
    assert!(cases.len() >= 10);
    check_or_record(
        AREA,
        "merge_cases.json",
        &json!({
            "call": "reconcile(local, base, remote); conflicts are staged under local/sync/conflicts/<slug>/",
            "conflict_reasons": ["delete-confirm", "hub-db-divergence", "journal-rewrite", "same-path-edit"],
            "cases": cases,
        }),
    );
}

// --------------------------------------------------------------------------------------
// (4) tombstones: confirm-only delete, expiry, purge
// --------------------------------------------------------------------------------------

fn stage(home: &Path, slug: &str, files: &[(&str, &[u8])]) {
    for (name, bytes) in files {
        write(home, &format!("sync/conflicts/{slug}/{name}"), bytes);
    }
}

fn stone_json(slug: &str, created: &str) -> Vec<u8> {
    let created_at = DateTime::parse_from_rfc3339(created).unwrap();
    serde_json::to_vec(&Tombstone {
        slug: slug.into(),
        path: slug.replace("__", "/"),
        created_at: created.into(),
        expires_at: (created_at + Duration::days(DEFAULT_RETENTION_DAYS)).to_rfc3339(),
        content_hash: "aa".into(),
        policy: "confirm-only".into(),
    })
    .unwrap()
}

fn audit_rows(store: &HubStore) -> Value {
    Value::Array(
        store
            .list_audit_events(false)
            .unwrap()
            .into_iter()
            .map(|e| {
                json!({
                    "root_path": e.root_path,
                    "path": e.path,
                    "operation": e.operation,
                    "process_json": serde_json::from_str::<Value>(&e.process_json).unwrap(),
                    "content_hash": e.content_hash,
                    "status": e.status,
                })
            })
            .collect(),
    )
}

fn err_text<T: std::fmt::Debug>(r: Result<T, crate::sync::SyncError>) -> Value {
    json!(r.unwrap_err().to_string())
}

fn confirm_cases() -> Value {
    let mut out = Map::new();

    // a. Real reconcile stages a delete-confirm; confirm removes live and writes a stone.
    let root = tempdir().unwrap();
    let home = root.path().join("home");
    let store = HubStore::open(&home).unwrap();
    write(&home, "markdown/gone.md", b"G");
    let base = root.path().join("base");
    let remote = root.path().join("remote");
    write(&base, "markdown/gone.md", b"G");
    fs::create_dir_all(&remote).unwrap();
    let first = reconcile(&home, &base, &remote).unwrap();
    let stone = confirm_delete(&store, "markdown__gone.md").unwrap();
    let raw = fs::read(home.join("sync/tombstones/markdown__gone.md.json")).unwrap();
    let created = DateTime::parse_from_rfc3339(&stone.created_at).unwrap();
    let expires = DateTime::parse_from_rfc3339(&stone.expires_at).unwrap();
    let second = reconcile(&home, &base, &remote).unwrap();
    let raw_text = String::from_utf8(raw).unwrap();
    let field_order: Vec<String> = {
        let fields = [
            "slug",
            "path",
            "created_at",
            "expires_at",
            "content_hash",
            "policy",
        ];
        fields
            .iter()
            .map(|k| (raw_text.find(&format!("\"{k}\"")).unwrap(), k.to_string()))
            .collect::<BTreeMap<_, _>>()
            .into_values()
            .collect()
    };
    let mut stone_value = serde_json::to_value(&stone).unwrap();
    stone_value["created_at"] = json!("<rfc3339 now>");
    stone_value["expires_at"] = json!("<created_at + 30 days>");
    out.insert(
        "reconcile_then_confirm".into(),
        json!({
            "first_reconcile": serde_json::to_value(&first).unwrap(),
            "tombstone": stone_value,
            "content_hash_is_sha256_of_live": stone.content_hash == sha256_hex(b"G"),
            "expires_minus_created_seconds": (expires - created).num_seconds(),
            "created_at_offset_is_utc_plus_00_00": stone.created_at.ends_with("+00:00"),
            "tombstone_file": "sync/tombstones/markdown__gone.md.json",
            "tombstone_json_field_order": field_order,
            "tombstone_json_is_compact": !raw_text.contains('\n'),
            "live_exists_after": home.join("markdown/gone.md").exists(),
            "conflict_dir_kept": home.join("sync/conflicts/markdown__gone.md/local").is_file(),
            "lock_released": !home.join("sync/lock").exists(),
            "second_reconcile_after_confirm": serde_json::to_value(&second).unwrap(),
            "list_tombstones_slugs": list_tombstones(&home).unwrap().into_iter().map(|t| t.slug).collect::<Vec<_>>(),
            "audit": audit_rows(&store),
        }),
    );

    // a2. reconcile never reads tombstones: a remote re-add after confirm is either a
    // fresh delete-confirm (base still has the path) or applied (base without it).
    write(&remote, "markdown/gone.md", b"G2");
    let readd_with_base = reconcile(&home, &base, &remote).unwrap();
    let (live_with_base, conflicts_with_base) = local_after(&home);
    let empty_base = root.path().join("empty-base");
    fs::create_dir_all(&empty_base).unwrap();
    let readd_without_base = reconcile(&home, &empty_base, &remote).unwrap();
    let (live_without_base, _) = local_after(&home);
    out.insert(
        "remote_readd_after_tombstone".into(),
        json!({
            "with_base": {
                "result": serde_json::to_value(&readd_with_base).unwrap(),
                "live_gone_md": live_with_base.get("markdown/gone.md"),
                "conflict": conflicts_with_base.get("markdown__gone.md"),
            },
            "without_base": {
                "result": serde_json::to_value(&readd_without_base).unwrap(),
                "live_gone_md": live_without_base.get("markdown/gone.md"),
            },
            "tombstone_still_listed": list_tombstones(&home).unwrap().iter().any(|t| t.slug == "markdown__gone.md"),
        }),
    );

    // b. Fallback: reason is not delete-confirm, but remote is missing and local present.
    stage(
        &home,
        "notes__f.txt",
        &[("reason.txt", b"same-path-edit"), ("local", b"F")],
    );
    let fallback = confirm_delete(&store, "notes__f.txt").unwrap();
    out.insert(
        "fallback_remote_missing_local_present".into(),
        json!({
            "path": fallback.path,
            "content_hash_is_sha256_of_conflict_local": fallback.content_hash == sha256_hex(b"F"),
            "note": "no path.txt: path is slug with __ -> /",
        }),
    );

    // c. Missing local and live: content_hash is empty. reason delete-confirm.
    stage(
        &home,
        "notes__empty.txt",
        &[
            ("reason.txt", b"delete-confirm\n"),
            ("path.txt", b"notes/empty.txt"),
        ],
    );
    let empty = confirm_delete(&store, "notes__empty.txt").unwrap();
    out.insert(
        "no_local_no_live".into(),
        json!({ "content_hash": empty.content_hash, "reason_is_trimmed": true }),
    );

    // d. Refusals.
    stage(
        &home,
        "notes__both.txt",
        &[
            ("reason.txt", b"same-path-edit"),
            ("local", b"L"),
            ("remote", b"R"),
        ],
    );
    stage(
        &home,
        "hub.db",
        &[
            ("reason.txt", b"delete-confirm"),
            ("path.txt", b"hub.db"),
            ("local", b"snap"),
        ],
    );
    out.insert(
        "refusals".into(),
        json!({
            "not_delete_confirm": err_text(confirm_delete(&store, "notes__both.txt")),
            "hub_db": err_text(confirm_delete(&store, "hub.db")),
            "missing_conflict": err_text(confirm_delete(&store, "notes__nope.txt")),
            "slug_dotdot": err_text(confirm_delete(&store, "..")),
            "slug_with_slash": err_text(confirm_delete(&store, "a/b")),
            "slug_empty": err_text(confirm_delete(&store, "")),
        }),
    );
    out.insert("audit_after_all".into(), audit_rows(&store));
    Value::Object(out)
}

const NOW: &str = "2026-01-31T00:00:00+00:00";

fn expiry_cases() -> Value {
    let root = tempdir().unwrap();
    let home = root.path();
    let now: DateTime<Utc> = DateTime::parse_from_rfc3339(NOW).unwrap().into();
    let stones_dir = home.join("sync/tombstones");
    fs::create_dir_all(&stones_dir).unwrap();
    let put_stone = |name: &str, body: &[u8]| fs::write(stones_dir.join(name), body).unwrap();
    // created = now - 30d: expires exactly at now (expired, inclusive).
    put_stone(
        "t__exact.json",
        &stone_json("t__exact", "2026-01-01T00:00:00+00:00"),
    );
    // one second later: not expired.
    put_stone(
        "t__plus1s.json",
        &stone_json("t__plus1s", "2026-01-01T00:00:01+00:00"),
    );
    // one second earlier: expired.
    put_stone(
        "t__minus1s.json",
        &stone_json("t__minus1s", "2025-12-31T23:59:59+00:00"),
    );
    // non-UTC offset, same instant as exact.
    put_stone(
        "t__offset.json",
        &stone_json("t__offset", "2026-01-01T02:00:00+02:00"),
    );
    // malformed expires_at: never listed.
    put_stone(
        "t__baddate.json",
        br#"{"slug":"t__baddate","path":"t/baddate","created_at":"x","expires_at":"not-a-date","content_hash":"","policy":"confirm-only"}"#,
    );
    // unparseable JSON: skipped by list_tombstones.
    put_stone("t__garbage.json", b"{not json");
    // not .json / invalid slug: skipped.
    put_stone("readme.txt", b"ignored");
    put_stone("..json", &stone_json(".", "2020-01-01T00:00:00+00:00"));
    // The stored slug field is what is reported, not the file name.
    put_stone(
        "t__renamed.json",
        &stone_json("t__inside", "2020-01-01T00:00:00+00:00"),
    );

    let conflicts = home.join("sync/conflicts");
    let put = |slug: &str, file: &str, body: &[u8]| {
        write(&conflicts.join(slug), file, body);
    };
    put("c__exact", "created_at.txt", b"2026-01-01T00:00:00+00:00");
    put("c__plus1s", "created_at.txt", b"2026-01-01T00:00:01Z");
    put("c__trimmed", "created_at.txt", b"  2025-06-01T00:00:00Z\n");
    put("c__decision", "created_at.txt", b"not-a-date");
    put(
        "c__decision",
        "decision.json",
        br#"{"decided_at":"2025-01-01T12:00:00+01:00"}"#,
    );
    // No usable created_at/decision: falls back to directory mtime (after NOW, so kept).
    put("c__mtime", "local", b"x");
    // A plain file in conflicts/ is not a conflict.
    write(&conflicts, "c__file", b"not a dir");
    // Same slug as a tombstone: both kinds listed, sorted by slug then kind.
    put("t__minus1s", "created_at.txt", b"2025-01-01T00:00:00Z");

    let at = |when: DateTime<Utc>| {
        serde_json::to_value(expired_cleanup_candidates(home, when).unwrap()).unwrap()
    };
    json!({
        "retention_days": DEFAULT_RETENTION_DAYS,
        "rule": "tombstone expired when expires_at <= now; conflict expired when aged_at + 30 days <= now; aged_at = created_at.txt, else decision.json decided_at, else directory mtime",
        "now": NOW,
        "tombstone_files": tree(&stones_dir).into_iter().map(|(k, v)| (k, content(&v))).collect::<Map<_, _>>(),
        "conflict_files": tree(&conflicts).into_iter().map(|(k, v)| (k, content(&v))).collect::<Map<_, _>>(),
        "list_tombstones": serde_json::to_value(list_tombstones(home).unwrap()).unwrap(),
        "candidates_at_now": at(now),
        "candidates_at_now_minus_1s": at(now - Duration::seconds(1)),
        "candidates_at_now_plus_1s": at(now + Duration::seconds(1)),
        "listing_deletes_nothing": stones_dir.join("t__exact.json").is_file(),
    })
}

fn purge_cases() -> Value {
    let root = tempdir().unwrap();
    let home = root.path().join("home");
    let store = HubStore::open(&home).unwrap();
    let stones = home.join("sync/tombstones");
    fs::create_dir_all(&stones).unwrap();
    let old = "2020-01-01T00:00:00+00:00";
    let fresh = "2200-01-01T00:00:00+00:00";
    for (slug, created) in [
        ("markdown__old.md", old),
        ("markdown__old2.md", old),
        ("markdown__old3.md", old),
        ("markdown__fresh.md", fresh),
    ] {
        fs::write(
            stones.join(format!("{slug}.json")),
            stone_json(slug, created),
        )
        .unwrap();
    }
    stage(
        &home,
        "markdown__old.md",
        &[("created_at.txt", old.as_bytes())],
    );
    stage(
        &home,
        "notes__oldc.txt",
        &[("created_at.txt", old.as_bytes())],
    );
    stage(
        &home,
        "notes__freshc.txt",
        &[("created_at.txt", fresh.as_bytes())],
    );

    let state = |store: &HubStore| {
        json!({
            "files": tree(&home.join("sync")).into_keys().filter(|k| k.starts_with("tombstones/") || k.starts_with("conflicts/")).collect::<Vec<_>>(),
            "audit": audit_rows(store),
        })
    };
    let report = |r: Result<crate::sync::PurgeReport, crate::sync::SyncError>| match r {
        Ok(rep) => json!({ "ok": rep.purged }),
        Err(e) => json!({ "err": e.to_string() }),
    };
    let mut steps = Vec::new();
    steps.push(json!({ "call": "initial", "state": state(&store) }));
    let calls: Vec<(&str, Vec<String>, bool)> = vec![
        ("no slugs, confirm_all=false", vec![], false),
        ("non-expired slug", vec!["markdown__fresh.md".into()], false),
        ("unknown slug", vec!["markdown__nope.md".into()], false),
        ("invalid slug", vec!["..".into()], false),
        (
            "expired slug with tombstone and conflict",
            vec!["markdown__old.md".into()],
            false,
        ),
        (
            "explicit slug plus confirm_all=true purges only the slug",
            vec!["markdown__old2.md".into()],
            true,
        ),
        ("confirm_all=true, no slugs", vec![], true),
        ("confirm_all=true again: nothing expired", vec![], true),
    ];
    for (call, slugs, all) in calls {
        let result = report(purge_expired(&store, &slugs, all));
        steps.push(json!({
            "call": call,
            "slugs": slugs,
            "confirm_all_expired": all,
            "result": result,
            "state": state(&store),
        }));
    }
    json!({
        "note": "purge_expired uses the real clock; stones are dated 2020 (expired) or 2200 (fresh)",
        "steps": steps,
    })
}

#[test]
fn tombstone_rules() {
    let value = json!({
        "confirm_delete": confirm_cases(),
        "expiry": expiry_cases(),
        "purge": purge_cases(),
    });
    // Not normalized: the fixed timestamps are the data. Volatile values were
    // replaced by placeholders where they were read.
    check_or_record(AREA, "tombstone_rules.json", &value);
}
