"""Owner-started cloud sync of the hub home (``crates/hub/src/sync``, ``commands/hub/sync.rs``).

Standard library only; sealing and opening CAS1 objects runs in the ``sync`` worker.

| Module | Rust | What |
| --- | --- | --- |
| ``errors`` | ``mod.rs`` | ``SyncError`` (invalid 400, not found 404, precondition 409) |
| ``types`` | ``types.rs``, ``policy.rs``, ``layout.rs`` | ids, categories, policies, prefixes |
| ``key``, ``crypto`` | ``key.rs``, ``crypto.rs`` | ``keys/cloud-sync.key``; CAS1 framing |
| ``drive`` | ``client.rs``, ``fs_drive.rs`` | ``DriveClient``, ``FakeDrive``, ``FsDrive`` |
| ``transport`` | ``google_http.rs`` | ``Transport``, ``ScriptedTransport`` (no live HTTP) |
| ``credentials``, ``auth`` | ``secret``, ``*_auth.rs`` | injectable secret lookup; token parsing |
| ``google`` ... ``dropbox`` | ``google.rs`` ... ``dropbox.rs`` | cloud adapters over a transport |
| ``snapshot``, ``merge``, ``rebase`` | same | upload, download, three-way merge, audit rebase |
| ``review``, ``tombstone`` | same | owner conflict choices, confirm-only deletes, purge |
| ``trust``, ``ops``, ``history`` | same | devices, limits and resume, history and diagnostics |
| ``plan`` | ``plan.rs`` | the plan and the locked run |
| ``audit`` | ``HubStore::record_audit_for_sync`` | audit rows written under the sync lock |

The sync commands use ``FsDrive`` (``CA_SYNC_FAKE_ROOT`` or ``<home>/sync/remote``), as Rust's do.
"""
