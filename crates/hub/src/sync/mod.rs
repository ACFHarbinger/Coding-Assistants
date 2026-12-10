//! Cloud Drive synchronization domain (S1–S12 / #91–#102).
//!
//! Provider-neutral contracts, local `cloud-sync.key`, CAS1 objects, a
//! Google Drive `drive.appdata` adapter, optional Firebase/Supabase/OneDrive/
//! Dropbox Auth identities plus private Storage, owner-started CLI/UI, a mutation-only Hub lock,
//! encrypted snapshot transfer, three-way reconcile with fork-aware
//! audit rebase, owner conflict review, confirm-only tombstones, device
//! trust, resumable owner retry, and redacted diagnostics. Never uploads
//! plaintext or credentials. Live `hub.db` is never replaced. Revoke
//! does not rotate the key. Reserved recovery envelope stays unused.

mod client;
mod crypto;
mod dropbox;
mod dropbox_auth;
mod firebase;
mod firebase_auth;
mod fs_drive;
mod google;
mod google_auth;
mod google_http;
mod history;
mod journal;
mod key;
mod layout;
mod lock;
pub(crate) mod merge;
mod onedrive;
mod onedrive_auth;
mod ops;
mod pack;
mod plan;
pub mod policy;
mod rebase;
mod review;
pub(crate) mod snapshot;
mod supabase;
mod supabase_auth;
mod tombstone;
mod trust;
mod types;

pub use client::{DriveClient, FakeDrive, RemoteObject, ReplicaAdvance, ReplicaPut};
pub use crypto::{decrypt_object, encrypt_object};
pub use dropbox::DropboxStorage;
pub use dropbox_auth::{
    dropbox_account, parse_access_token as parse_dropbox_access_token,
    resolve_access_token as resolve_dropbox_access_token, DROPBOX_ACCESS_TOKEN_KEY,
};
pub use firebase::FirebaseStorage;
pub use firebase_auth::{
    firebase_account, parse_id_token, resolve_api_key, resolve_bucket,
    resolve_refresh_token as resolve_firebase_refresh_token,
    token_request_form as firebase_token_request_form, API_KEY as FIREBASE_API_KEY,
    REFRESH_TOKEN_KEY as FIREBASE_REFRESH_TOKEN_KEY, SECURE_TOKEN_URL,
    STORAGE_BUCKET_KEY as FIREBASE_STORAGE_BUCKET,
};
pub use fs_drive::FsDrive;
pub use google::GoogleDrive;
pub use google_auth::{
    parse_access_token, resolve_refresh_token, token_request_form, DRIVE_APPDATA_SCOPE,
    REFRESH_TOKEN_KEY, TOKEN_URL,
};
pub use google_http::{HttpResponse, Transport, UreqTransport};
pub use history::{
    append_history, export_diagnostics, list_history, Diagnostics, HistoryEntry, TrustExport,
    HISTORY_LIMIT,
};
pub use key::CloudSyncKey;
pub use layout::{device_prefix, manifests_prefix, replica_prefix};
pub use lock::{
    acquire_persisted, is_held, read as read_lock, release, LockFile, SyncLockGuard, LOCKED_MESSAGE,
};
pub use onedrive::OneDriveStorage;
pub use onedrive_auth::{
    onedrive_account, parse_access_token as parse_onedrive_access_token,
    resolve_client_id as resolve_onedrive_client_id,
    resolve_refresh_token as resolve_onedrive_refresh_token,
    token_request_form as onedrive_token_request_form,
    APP_FOLDER_SCOPE as ONEDRIVE_APP_FOLDER_SCOPE, ONEDRIVE_CLIENT_ID_KEY,
    ONEDRIVE_REFRESH_TOKEN_KEY, TOKEN_URL as ONEDRIVE_TOKEN_URL,
};
pub use ops::{
    begin_resume, clear_resume, ensure_limits, load_resume, pending_retry, write_limits,
    ResumeDone, ResumeState, SyncLimits, DEFAULT_MAX_BYTES, DEFAULT_MAX_CONCURRENT,
    DEFAULT_MAX_OBJECTS, QUOTA_WARNING,
};
pub use pack::seal_and_put;
pub use plan::{build_plan, run_locked, start_persisted, SyncPlan, SyncSession};
pub use review::{apply_choice, list_conflicts, ConflictChoice, ConflictDecision, ConflictItem};
pub use supabase::SupabaseStorage;
pub use supabase_auth::{
    parse_access_token as parse_supabase_access_token, parse_project_url,
    resolve_access_token as resolve_supabase_access_token,
    resolve_bucket as resolve_supabase_bucket, resolve_url as resolve_supabase_url,
    supabase_account, SUPABASE_ACCESS_TOKEN_KEY, SUPABASE_STORAGE_BUCKET_KEY, SUPABASE_URL_KEY,
};
pub use tombstone::{
    confirm_delete, expired_cleanup_candidates, list_tombstones, purge_expired, CleanupCandidate,
    PurgeReport, Tombstone, DEFAULT_RETENTION_DAYS,
};
pub use trust::{
    ensure_local_device, list_trust, may_accept, register, retrust, revoke, TrustEntry, TrustList,
    TrustStatus,
};
pub use types::{
    BlobId, Category, CategoryPolicy, DeviceId, DeviceIdentity, ETag, Manifest, ManifestEntry,
    ObjectKind, ProviderKind, RemotePrefix, Snapshot, SyncConfig, SyncResult, TrustedAccount,
};

/// Sync failures. Messages must never include tokens, keys, or ciphertext.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum SyncError {
    #[error("precondition failed")]
    Precondition,
    #[error("not found")]
    NotFound,
    #[error("{0}")]
    Invalid(String),
}
