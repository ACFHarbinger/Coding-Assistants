# Sync object and replica format (CAS1)

Hand-written notes for the port, next to fixtures recorded by
`crates/hub/src/golden_rec/sync.rs` (sources: `crates/hub/src/sync/crypto.rs`,
`key.rs`, `pack.rs`, `snapshot.rs`, `fs_drive.rs`, `types.rs`).

## Key

- `keys/cloud-sync.key` in the hub home: exactly 32 raw bytes, mode 0600.
- **No key derivation.** The 32 bytes are the ChaCha20-Poly1305 key as is.
- Never uploaded (category `cloud_sync_key`, policy `local_only`).
- The fixture key `snapshot_key.bin` is the synthetic test key
  `00 01 02 ... 1f`. It is not a real key.

## Object framing (one CAS1 object)

```
offset  len  field
0       4    magic   "CAS1" (43 41 53 31)
4       1    version 0x01
5       1    kind    0 = blob, 1 = manifest, 2 = snapshot (hub.db)
6       12   nonce   random per object (SystemRandom), never reused
18      n    ciphertext of the plaintext (same length as the plaintext)
18+n    16   Poly1305 tag
```

- Cipher: ChaCha20-Poly1305 (IETF, 96-bit nonce), via `ring`.
- AAD: the first 6 bytes only (`magic || version || kind`). The nonce is
  **not** part of the AAD.
- Overhead: 34 bytes (18 header + 16 tag).
- A fresh nonce on every seal means the same plaintext gives different
  bytes every time. That is why check mode decrypts the stored bundle and
  compares plaintexts instead of comparing ciphertext bytes.
- Decrypt fails closed on: length < 34, wrong magic, version != 1, unknown
  kind byte, wrong key or any tampered byte.

## Names on the drive

- Blob id = lowercase hex SHA-256 of the **ciphertext** (64 chars). It is the
  only remote file name.
- `FsDrive` stores `<root>/replica/<blob id>` and a sibling
  `<root>/replica/<blob id>.etag` whose text is the SHA-256 hex of the stored
  bytes, which is the blob id again (`drive_layout.json`).
- Prefixes: `replica/`, `manifests/`, and `devices/<first 32 hex of
  sha256(device uuid string)>/` (`drive_layout.json` -> `prefixes`).

## Replica and manifest

- `upload_home` seals every uploadable file (in Rust `PathBuf` order, which
  compares component by component, so `notes/x` sorts before `notes.old/x`;
  manifest `entries` keep that order), then a
  manifest object, all under `replica/`, then deletes every other object in
  `replica/` (prune). Excluded: `keys/`, `sync/`, `settings.toml`,
  `secrets.vault` (local-only), `cache/`, `caches/`, `tmp/`, `wake/` (exclude),
  and `hub.db-wal` / `hub.db-shm`. Only the `hub.db` main file is copied, so
  data still in the WAL is not carried.
- `hub.db` is sealed with kind 2 (snapshot); every other file with kind 0.
- The manifest is compact JSON (`serde_json::to_vec`), fields in the order
  `format_version, device_id, schema_version, entries`; each entry is
  `blob_id, relative_path, category, content_hash, size, kind`.
  `content_hash` is SHA-256 hex of the **plaintext**, `size` the plaintext
  length, `schema_version` a string.
- There is no pointer to the manifest: a reader trial-decrypts every object in
  `replica/` and keeps the one whose kind byte is 1. More than one manifest is
  an error; objects that do not decrypt are skipped.
- `download_home` refuses a manifest whose `device_id` is not trusted in the
  local `sync/trust.json`, verifies kind and `content_hash` of each entry,
  writes plaintexts under `sync/staging/restore/`, then runs the three-way
  merge (`merge_cases.json`). Live `hub.db` is never replaced.

## Fixture files

| file | what |
| --- | --- |
| `snapshot_structure.json` | framing per object and the manifest, blob ids relabelled `<blob:path>` |
| `snapshot_obj_*.cas1`, `snapshot_key.bin`, `snapshot_index.json`, `snapshot_manifest_plain.json` | one real replica (written once; see below) |
| `snapshot_import.json` | Rust `download_home` over the stored replica on a second device |
| `drive_layout.json` | files `FsDrive` and `upload_home` write, quota stop and resume.json |
| `merge_cases.json` | three-way `reconcile` cases |
| `tombstone_rules.json` | confirm-only delete, expiry boundaries and purge |

`snapshot_index.json` maps each blob id (sha256 of the `.cas1` file) to its
fixture file. The bundle is recorded once: a re-record keeps it while it still
validates (key, blob ids, kinds, plaintext hashes, seeded plaintexts), so the
bytes change only when the format does. `hub.db` inside it is a real empty
SQLite hub from `HubStore::open`; its size and hash are marked `<volatile>` in
the JSON fixtures.

## Tombstones (summary; data in `tombstone_rules.json`)

- `sync/tombstones/<slug>.json`, compact JSON, fields `slug, path,
  created_at, expires_at, content_hash, policy`; `policy` is `confirm-only`.
- `created_at` is `Utc::now().to_rfc3339()` (nanoseconds, `+00:00`);
  `expires_at` = `created_at` + 30 days (`DEFAULT_RETENTION_DAYS`).
- A tombstone is expired when `expires_at <= now`. A conflict directory is
  expired when its age + 30 days `<= now`; age is `created_at.txt`, else
  `decision.json` `decided_at`, else the directory mtime.
