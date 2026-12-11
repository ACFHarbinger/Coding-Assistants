# Audit hash chain

Recorded by `crates/hub/src/golden_rec/audit.rs` from
`crates/hub/src/store/policies/audit_events.rs` (`insert_audit_event`,
`HubStore::verify_audit_chain`).

## One chain, one table

The Hub has a single hash chain: the `audit_events` table. Every writer appends to
it through `insert_audit_event`: observed file changes (`ca audit watch`), settings
and role changes (`root_path = "settings"`), Danger purges, wake resolutions
(`wake.resolved`), quota snapshots, Claude Code permission relays
(`root_path = "claude_channel_permission"`), oversight rows, guardrail trips, review
corrections, handoff and branch routing rows, scorecard probes and sync rows
(`root_path = "sync"`). There is no separate roster, settings or wake chain.

Columns: `id, root_path, path, operation, observed_at, process_json, content_hash,
previous_hash, event_hash, status`. Chain order is SQLite `rowid` order.

## Writing an event

1. `id` = new random UUID v4, lowercase hyphenated.
2. `observed_at` = `chrono::Utc::now().to_rfc3339()`, e.g.
   `2026-12-10T22:11:44.211081939+00:00` (offset written `+00:00`, fraction as many
   digits as chrono needs: 0, 3, 6 or 9).
3. `previous_hash` = `event_hash` of the row with the highest `rowid`, or **null**
   for the first row (genesis). Null, not an empty string and not 64 zeros.
4. `content_hash` is supplied by the caller and not computed by the chain. `ca audit
   watch` passes lowercase hex SHA-256 of the file bytes, or null when the file
   cannot be read (removed). Sync replays copy the replayed row's hash. Every other
   writer passes null.
5. `event_hash` = lowercase hex SHA-256 of the UTF-8 bytes of a compact JSON object
   with exactly these eight keys, in this (sorted) order:

   `content_hash, id, observed_at, operation, path, previous_hash, process_json, root_path`

   * Compact: separators `,` and `:` with no spaces, no trailing newline.
   * Keys sorted bytewise (serde_json without `preserve_order`).
   * Every value is a JSON string or `null`; null keys are still present.
   * `process_json` is itself a JSON text, embedded as a string (so its quotes are
     escaped).
   * Non-ASCII is written as raw UTF-8, never `\uXXXX`. Only `"`, `\` and control
     characters U+0000 to U+001F are escaped (`\b \f \n \r \t`, otherwise
     `\u00xx` lowercase). Python equivalent:
     `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`.
     Event 1 in `chain.json` (path `notes/résumé ✓.md`) fails with the default
     `ensure_ascii=True`.
   * `root_path` and `path` are `Path::to_string_lossy()` of the caller's paths.
6. `status` starts as `pending` (settings, oversight and Danger rows are set to
   `approved` right after). Allowed values: `pending`, `approved`, `quarantined`.
   **`status` and `rowid` are not hashed**, so status changes never break the chain.

## Verifying

`verify_audit_chain` walks rows in `rowid` order with `previous = null`. For each row:
if `previous_hash != previous`, the result is the error
`audit chain link broken at <id>`. Otherwise it recomputes the hash as above, and a
difference gives `audit event hash mismatch at <id>`. Then `previous = event_hash`.
The first failing row stops the walk. Success returns the row count. Errors print
through `HubError::Invalid` as `invalid argument: <message>`.

## Files

* `chain.json`: the raw chain from one run (10 events, 10 operations). Per event:
  every stored column plus `rowid`, `event_hash_input_utf8` (the exact hashed
  text), and `content_hash_input_utf8` (the bytes behind a non-null
  `content_hash`). Written once. Every test run re-validates it with the Rust code
  and runs `verify_audit_chain` on a hub.db rebuilt from its rows.
  Re-record only on purpose: `CA_GOLDEN_RECORD=1 CA_GOLDEN_AUDIT_RERECORD=1`.
* `tampered.json`: four edits of `chain.json` and the verifier's text for each:
  content edited (hash mismatch at that row), content edited and that row rehashed
  (link broken at the next row), a row deleted (link broken at the next row), and
  only `status` changed (still verifies). Derived from `chain.json`, byte-compared.
* `shape.json`: a fresh run with ids, times, hashes and the temp data dir replaced
  by placeholders. Byte-compared. Shows which store call writes which row.
