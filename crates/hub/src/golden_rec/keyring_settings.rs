//! Golden recorder, lane P1 unit `keyring_settings` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/keyring_settings/.
//!
//! Two invariants from §7:
//!
//! * **Keyring entries.** Names only: the keychain service, every credential key, the
//!   env-var fallbacks and the resolution order. The real OS keyring is never touched.
//!   The resolver is exercised against an encrypted-file backend in a temp dir holding
//!   synthetic values. One synthetic file vault (with a synthetic, fixed seed) is
//!   recorded once so the Python port can prove it reads a Rust-written vault.
//! * **`settings.toml`.** What a fresh store writes, the file after each setter family,
//!   the effective-settings JSON, and the load status of malformed inputs.
//!
//! Text fixtures (`.toml`) are compared byte for byte in check mode, like
//! [`golden::check_or_record`] does for JSON.

use crate::golden::{self, check_or_record, Normalizer};
use crate::secret::file_backend::{FileBackend, FILE_VAULT_DOMAIN};
use crate::secret::file_crypto::{
    decrypt_payload, DEFAULT_PBKDF2_ITERATIONS, HEADER_LEN, NONCE_LEN, SALT_LEN, TAG_LEN,
    VAULT_MAGIC, VAULT_VERSION,
};
use crate::secret::keyring_backend::Envelope;
use crate::secret::{
    resolve_with, validate_key, SecretBackend, BACKEND_OVERRIDE_ENV, CATALOG, KEYCHAIN_SERVICE,
};
use crate::settings::{
    EmbeddingProvider, HarnessSettings, LoadStatus, ProviderProfile, SandboxStrictness,
    ScorecardVisibility, SecretReference, SettingsField, SettingsStore,
};
use serde_json::{json, Value};
use std::path::Path;

const AREA: &str = "keyring_settings";

/// Synthetic workspace identities. Settings keeps them as plain strings; nothing on
/// disk is needed.
const WS_ALPHA: &str = "/work/alpha";
const WS_BETA: &str = "/work/beta";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/// Text twin of [`golden::check_or_record`] for `.toml` fixtures.
fn check_or_record_text(name: &str, text: &str) {
    let path = golden::fixture_path(AREA, name);
    if golden::recording() {
        std::fs::create_dir_all(path.parent().unwrap()).expect("create fixture dir");
        std::fs::write(&path, text).expect("write fixture");
        return;
    }
    let stored = std::fs::read_to_string(&path).unwrap_or_else(|_| {
        panic!(
            "missing golden fixture {}; record it with {}=1",
            path.display(),
            golden::RECORD_ENV
        )
    });
    if stored != text {
        let at = stored
            .lines()
            .zip(text.lines())
            .position(|(a, b)| a != b)
            .map(|i| i + 1)
            .unwrap_or_else(|| stored.lines().count().min(text.lines().count()) + 1);
        panic!(
            "golden fixture {} differs from the Rust output at line {at}; \
             re-record with {}=1 only if the change is intended",
            path.display(),
            golden::RECORD_ENV
        );
    }
}

fn normalizer_for(dir: &Path) -> Normalizer {
    let mut n = Normalizer::new();
    n.add_path(dir.display().to_string(), "<data_dir>");
    if let Ok(canon) = dir.canonicalize() {
        n.add_path(canon.display().to_string(), "<data_dir>");
    }
    n
}

fn saved_text(store: &SettingsStore) -> String {
    std::fs::read_to_string(store.path()).expect("settings.toml after save")
}

fn status_json(status: &LoadStatus) -> Value {
    match status {
        LoadStatus::Missing => json!({ "status": "missing" }),
        LoadStatus::Loaded => json!({ "status": "loaded" }),
        LoadStatus::Invalid { reason } => json!({ "status": "invalid", "reason": reason }),
        LoadStatus::Unreadable { reason } => json!({ "status": "unreadable", "reason": reason }),
    }
}

fn profile(name: &str, provider: &str, secret: SecretReference) -> ProviderProfile {
    ProviderProfile {
        name: name.into(),
        provider: provider.into(),
        model: Some(format!("{provider}-synthetic-model")),
        base_url: Some("https://api.example.invalid/v1".into()),
        secret,
    }
}

fn keychain_ref(id: &str) -> SecretReference {
    SecretReference::Keychain { id: id.into() }
}

fn env_ref(name: &str) -> SecretReference {
    SecretReference::EnvVar { name: name.into() }
}

// ---------------------------------------------------------------------------
// (1) keyring.json: names only
// ---------------------------------------------------------------------------

/// Which side [`resolve_with`] answered from, given synthetic values on each side.
fn resolution_case(
    backend: &FileBackend,
    key: &str,
    vault: Option<&str>,
    env: Option<&'static str>,
) -> Value {
    match vault {
        Some(v) => backend.set(key, v).unwrap(),
        None => backend.delete(key).unwrap(),
    }
    let resolved = resolve_with(backend, |k| (k == key).then(|| env.map(String::from))?, key);
    let from = match resolved {
        None => "none",
        Some(s) if Some(s.expose()) == vault => "vault",
        Some(s) if Some(s.expose()) == env => "env",
        Some(_) => "unexpected",
    };
    let side = |v: Option<&str>| match v {
        None => "absent",
        Some(v) if v.trim().is_empty() => "blank",
        Some(_) => "set",
    };
    json!({ "vault": side(vault), "env": side(env), "resolved_from": from })
}

#[test]
fn keyring_names() {
    // Catalog: every credential/config field, with the key the vault uses for it.
    let catalog: Vec<Value> = CATALOG
        .iter()
        .map(|spec| {
            let mut row = serde_json::to_value(spec).unwrap();
            row["vaultKey"] = json!(spec.vault_key());
            row
        })
        .collect();
    let mut secret_vault_keys: Vec<&str> = CATALOG
        .iter()
        .filter(|f| f.secret)
        .map(|f| f.vault_key())
        .collect();
    secret_vault_keys.sort_unstable();
    secret_vault_keys.dedup();
    let mut env_fallbacks: Vec<&str> = CATALOG.iter().filter_map(|f| f.env_var).collect();
    env_fallbacks.sort_unstable();
    env_fallbacks.dedup();

    // Key constants that hub code passes to `secret::resolve` directly.
    let in_catalog = |k: &str| crate::secret::catalog::field_by_env_var(k).is_some();
    let resolver_constants: Vec<Value> = [
        ("peer::PEER_AUTH_KEY", crate::peer::PEER_AUTH_KEY),
        ("sync::REFRESH_TOKEN_KEY", crate::sync::REFRESH_TOKEN_KEY),
        (
            "sync::FIREBASE_REFRESH_TOKEN_KEY",
            crate::sync::FIREBASE_REFRESH_TOKEN_KEY,
        ),
        ("sync::FIREBASE_API_KEY", crate::sync::FIREBASE_API_KEY),
        (
            "sync::FIREBASE_STORAGE_BUCKET",
            crate::sync::FIREBASE_STORAGE_BUCKET,
        ),
        (
            "sync::ONEDRIVE_REFRESH_TOKEN_KEY",
            crate::sync::ONEDRIVE_REFRESH_TOKEN_KEY,
        ),
        (
            "sync::ONEDRIVE_CLIENT_ID_KEY",
            crate::sync::ONEDRIVE_CLIENT_ID_KEY,
        ),
        (
            "sync::DROPBOX_ACCESS_TOKEN_KEY",
            crate::sync::DROPBOX_ACCESS_TOKEN_KEY,
        ),
        (
            "sync::SUPABASE_ACCESS_TOKEN_KEY",
            crate::sync::SUPABASE_ACCESS_TOKEN_KEY,
        ),
        ("sync::SUPABASE_URL_KEY", crate::sync::SUPABASE_URL_KEY),
        (
            "sync::SUPABASE_STORAGE_BUCKET_KEY",
            crate::sync::SUPABASE_STORAGE_BUCKET_KEY,
        ),
    ]
    .iter()
    .map(|(name, key)| json!({ "const": name, "key": key, "inCatalog": in_catalog(key) }))
    .collect();

    // Literal keys that src-tauri passes to `hub::secret::resolve`. Copied from the
    // source (src-tauri is not reachable from hub tests); `inCatalog` is computed.
    let tauri_literal_keys: Vec<Value> = [
        "CURSOR_TOKEN",
        "DEEPSEEK_API_KEY",
        "GROK_BOT_API_KEY",
        "KIMI_API_KEY",
        "MISTRAL_ADMIN_API_KEY",
        "MODEL_API_KEY",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "XAI_API_KEY",
        "CA_TCP_AUTH_TOKEN",
    ]
    .iter()
    .map(|key| json!({ "key": key, "inCatalog": in_catalog(key) }))
    .collect();

    // External MCP servers read an env var at spawn (`AuthKind::ApiKey`).
    let external_mcp: Vec<Value> = crate::mcp::external::CATALOG
        .iter()
        .map(|server| {
            let auth = match server.auth {
                crate::mcp::external::AuthKind::None => json!({ "kind": "none" }),
                crate::mcp::external::AuthKind::ApiKey { env_var } => {
                    json!({ "kind": "api_key", "envVar": env_var })
                }
                crate::mcp::external::AuthKind::SessionLogin { setup_cmd } => {
                    json!({ "kind": "session_login", "setupCmd": setup_cmd })
                }
            };
            json!({ "key": server.key, "auth": auth })
        })
        .collect();

    // Keys built at run time.
    let dynamic_keys = json!({
        "a2aPush": {
            "example": crate::a2a::vault_key_for("<task_id>", "<config_id>"),
            "source": "hub::a2a::vault_key_for",
        },
        "endpoint": {
            "pattern": "endpoint.{fnv1a64(validated_url):016x}",
            "source": "src-tauri/src/client/endpoint_auth.rs (copied; not executed here)",
        },
        "linkedAccountTokenRef": {
            "pattern": "linked_account.token_ref column value (opaque vault key name)",
            "source": "src-tauri/src/commands/settings/credentials.rs hub_unlink_account",
        },
    });

    // Resolution order, run against a file backend in a temp dir.
    let dir = tempfile::tempdir().unwrap();
    let backend = FileBackend::with_paths(
        dir.path().join("secrets.vault"),
        dir.path().join(".vault_seed"),
    );
    let key = "CA_GOLDEN_SYNTHETIC_KEY";
    let resolution = vec![
        resolution_case(
            &backend,
            key,
            Some("synthetic-vault-value"),
            Some("synthetic-env-value"),
        ),
        resolution_case(&backend, key, None, Some("synthetic-env-value")),
        resolution_case(&backend, key, Some("   "), Some("synthetic-env-value")),
        resolution_case(&backend, key, Some("   "), Some("  ")),
        resolution_case(&backend, key, None, None),
    ];

    // Keychain password envelope: how a stored value is read back.
    let envelope_reads: Vec<Value> = [
        r#"{"secret":"synthetic-value","updated_at":1725000000}"#,
        r#"{"secret":"synthetic-value"}"#,
        r#"{"secret":"synthetic-value","updated_at":null}"#,
        r#"{"secret":"synthetic-value","updated_at":1725000000,"extra":true}"#,
        "synthetic-bare-value",
        r#"{"not_secret":"x"}"#,
        "",
    ]
    .iter()
    .map(|raw| {
        let (secret, updated_at) = Envelope::parse(raw);
        json!({ "stored": raw, "secret": secret, "updatedAt": updated_at })
    })
    .collect();
    // The write side: serde output of the envelope struct (field order, null handling).
    let written = |raw: &str| {
        let env: Envelope = serde_json::from_str(raw).unwrap();
        serde_json::to_string(&env).unwrap()
    };

    let key_validation: Vec<Value> = [
        "DEEPSEEK_API_KEY",
        "provider.deepseek.api_key",
        "mcp:perplexity-web",
        "a2a.push.task-1.cfg-1",
        "endpoint.0123456789abcdef",
        "",
        "has space",
        "evil/../path",
        "back\\slash",
        &"x".repeat(128),
        &"x".repeat(129),
    ]
    .iter()
    .map(|k| {
        let shown = if k.len() > 40 {
            format!("x*{}", k.len())
        } else {
            k.to_string()
        };
        json!({ "key": shown, "valid": validate_key(k).is_ok() })
    })
    .collect();

    let value = json!({
        "keychain": {
            "service": KEYCHAIN_SERVICE,
            "account": "the credential key itself (vault key)",
            "probeAccount": "__ca_probe__",
            "passwordFormat": {
                "writeExample": written(r#"{"secret":"synthetic-value","updated_at":1725000000}"#),
                "writeExampleNoTimestamp": written(r#"{"secret":"synthetic-value"}"#),
                "reads": envelope_reads,
            },
            "linuxRequiresEnv": "DBUS_SESSION_BUS_ADDRESS",
        },
        "fileVault": {
            "dirEnv": "CA_HOME",
            "dirDefault": "<home>/.coding-assistants",
            "vaultFile": "secrets.vault",
            "seedFile": ".vault_seed",
            "kdfContext": FILE_VAULT_DOMAIN,
            "magic": String::from_utf8_lossy(VAULT_MAGIC),
            "version": VAULT_VERSION,
            "pbkdf2Iterations": DEFAULT_PBKDF2_ITERATIONS,
            "saltLen": SALT_LEN,
            "nonceLen": NONCE_LEN,
            "tagLen": TAG_LEN,
            "headerLen": HEADER_LEN,
        },
        "backendSelection": {
            "overrideEnv": BACKEND_OVERRIDE_ENV,
            "order": [
                "CA_SECRET_BACKEND=file -> file vault",
                "CA_SECRET_BACKEND=keychain -> OS keychain",
                "otherwise OS keychain if its probe answers (cached per process), else file vault",
            ],
        },
        "resolveOrder": ["active backend (keychain or file vault)", "environment variable"],
        "resolveCases": resolution,
        "keyValidation": key_validation,
        "catalog": catalog,
        "secretVaultKeys": secret_vault_keys,
        "envFallbackNames": env_fallbacks,
        "hubResolverConstants": resolver_constants,
        "tauriLiteralKeys": tauri_literal_keys,
        "externalMcpAuth": external_mcp,
        "dynamicKeys": dynamic_keys,
    });
    let value = normalizer_for(dir.path()).normalize(value);
    check_or_record(AREA, "keyring.json", &value);
}

// ---------------------------------------------------------------------------
// (1b) A Rust-written file vault, recorded once
// ---------------------------------------------------------------------------

/// 32 fixed bytes. Synthetic key material for a vault that holds synthetic values.
const SYNTHETIC_SEED: &[u8; 32] = b"synthetic-golden-seed-not-secret";
const VAULT_ENTRIES: &[(&str, &str)] = &[
    ("DEEPSEEK_API_KEY", "synthetic-deepseek-value"),
    ("TELEGRAM_BOT_TOKEN", "synthetic-telegram-value"),
    ("a2a.push.task-1.cfg-1", "synthetic-push-value"),
];

/// The vault has a random salt and nonce, so it is written once (when missing) and
/// afterwards only validated: decrypt it with the stored seed and check every entry.
#[test]
fn file_vault_reads_back() {
    let vault_fixture = golden::fixture_path(AREA, "file-vault.vault");
    golden::record_bytes(AREA, "file-vault.seed", SYNTHETIC_SEED);
    if golden::recording() && !vault_fixture.exists() {
        let dir = tempfile::tempdir().unwrap();
        let seed = dir.path().join(".vault_seed");
        std::fs::write(&seed, SYNTHETIC_SEED).unwrap();
        let backend = FileBackend::with_paths(dir.path().join("secrets.vault"), seed);
        for (key, value) in VAULT_ENTRIES {
            backend.set(key, value).unwrap();
        }
        let bytes = std::fs::read(dir.path().join("secrets.vault")).unwrap();
        golden::record_bytes(AREA, "file-vault.vault", &bytes);
    }

    let stored = std::fs::read(&vault_fixture).expect("file-vault.vault fixture");
    let seed = std::fs::read(golden::fixture_path(AREA, "file-vault.seed")).unwrap();
    assert_eq!(seed, SYNTHETIC_SEED);

    // Read it through the real backend, from a copy (reads never write, but be safe).
    let dir = tempfile::tempdir().unwrap();
    std::fs::write(dir.path().join("secrets.vault"), &stored).unwrap();
    std::fs::write(dir.path().join(".vault_seed"), &seed).unwrap();
    let backend = FileBackend::with_paths(
        dir.path().join("secrets.vault"),
        dir.path().join(".vault_seed"),
    );
    for (key, value) in VAULT_ENTRIES {
        assert_eq!(backend.get(key).unwrap().unwrap().expose(), *value);
        assert!(matches!(backend.status(key).unwrap(), (true, Some(_))));
    }
    assert!(backend.get("NOT_IN_VAULT").unwrap().is_none());

    // Header and plaintext, derived from the stored bytes, so stable once recorded.
    let plaintext = decrypt_payload(&seed, FILE_VAULT_DOMAIN, &stored).unwrap();
    let entries: Value = serde_json::from_slice(&plaintext).unwrap();
    let iterations = u32::from_be_bytes(stored[5..9].try_into().unwrap());
    let value = json!({
        "vaultFixture": "file-vault.vault",
        "seedFixture": "file-vault.seed",
        "seedText": String::from_utf8_lossy(&seed),
        "kdf": {
            "algorithm": "PBKDF2-HMAC-SHA256",
            "ikm": "seed bytes + b':' + kdfContext",
            "kdfContext": FILE_VAULT_DOMAIN,
            "iterations": iterations,
        },
        "cipher": "ChaCha20-Poly1305, AAD = 37-byte header",
        "layout": {
            "magic": String::from_utf8_lossy(&stored[..4]),
            "version": stored[4],
            "headerLen": HEADER_LEN,
            "tagLen": TAG_LEN,
            "totalLen": stored.len(),
        },
        "plaintextEntries": entries,
    });
    check_or_record(AREA, "file-vault.json", &value);
}

// ---------------------------------------------------------------------------
// (2) settings.toml
// ---------------------------------------------------------------------------

#[test]
fn settings_default() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    assert_eq!(store.load().status, LoadStatus::Missing);
    store.save().unwrap();
    check_or_record_text("settings-default.toml", &saved_text(&store));
}

#[test]
fn settings_harness() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store
        .set_harness_settings(HarnessSettings {
            harness: "claude".into(),
            executable: "/opt/synthetic/bin/claude".into(),
            workdir: Some(WS_ALPHA.into()),
            capture_polling: false,
            inject_permission: true,
            default_model: Some("claude-synthetic-model".into()),
            default_effort: Some("high".into()),
        })
        .unwrap();
    // The Tauri full-record endpoint keeps model/effort when the caller omits them.
    let current = store.harness_settings("gemini").unwrap();
    store
        .set_harness_settings(HarnessSettings {
            inject_permission: false,
            ..current
        })
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-harness.toml", &saved_text(&store));
}

#[test]
fn settings_orchestration() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store.set_confirm_new_enrollment(false).unwrap();
    store.set_confirm_broadcast(false).unwrap();
    store.set_auto_enrollment_allowed(false).unwrap();
    store
        .set_sandbox_strictness(SandboxStrictness::Strict)
        .unwrap();
    store.set_export_enabled(false).unwrap();
    store.set_memory_recall_enabled(false).unwrap();
    store.set_memory_recall_limit(9).unwrap();
    store.set_allow_metered_quota_probes(false).unwrap();
    store.set_quota_auto_refresh_enabled(true).unwrap();
    store.set_a2a_enabled(true).unwrap();
    store.set_quota_auto_refresh_interval_secs(600).unwrap();
    store
        .set_scorecard_visibility(ScorecardVisibility::AllAgents)
        .unwrap();
    store
        .set_workspace_confirm_new_enrollment(WS_ALPHA, true)
        .unwrap();
    store
        .set_workspace_confirm_broadcast(WS_ALPHA, true)
        .unwrap();
    store
        .set_workspace_auto_enrollment_allowed(WS_ALPHA, true)
        .unwrap();
    store
        .set_workspace_sandbox_strictness(WS_ALPHA, SandboxStrictness::Permissive)
        .unwrap();
    store.set_workspace_export_enabled(WS_ALPHA, true).unwrap();
    store
        .set_workspace_memory_recall_enabled(WS_ALPHA, true)
        .unwrap();
    store
        .set_workspace_memory_recall_limit(WS_ALPHA, 3)
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-orchestration.toml", &saved_text(&store));

    // Rejected values leave the file as it was.
    let rejected = json!({
        "memoryRecallLimit0": store.set_memory_recall_limit(0).unwrap_err().to_string(),
        "memoryRecallLimit21": store.set_memory_recall_limit(21).unwrap_err().to_string(),
        "quotaInterval29": store.set_quota_auto_refresh_interval_secs(29).unwrap_err().to_string(),
        "quotaInterval3601": store.set_quota_auto_refresh_interval_secs(3601).unwrap_err().to_string(),
        "workspaceRecallLimit0": store.set_workspace_memory_recall_limit(WS_ALPHA, 0).unwrap_err().to_string(),
        "backupRetention0": store.set_backup_retention(0).unwrap_err().to_string(),
        "backupRetention21": store.set_backup_retention(21).unwrap_err().to_string(),
        "workspaceBlankPath": store.set_workspace_export_enabled("  ", true).unwrap_err().to_string(),
    });
    check_or_record(AREA, "setter-rejections.json", &rejected);
}

#[test]
fn settings_profiles() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store
        .upsert_profile(profile("work", "claude", keychain_ref("profile.work")))
        .unwrap();
    store
        .upsert_profile(profile("grok-env", "grok", env_ref("XAI_API_KEY")))
        .unwrap();
    store
        .upsert_profile(ProviderProfile {
            name: "login".into(),
            provider: "gemini".into(),
            model: None,
            base_url: None,
            secret: SecretReference::ProviderLogin,
        })
        .unwrap();
    store
        .set_workspace_default_profile(WS_ALPHA, "claude", "work")
        .unwrap();
    store
        .set_workspace_default_profile(WS_ALPHA, "grok", "grok-env")
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-profiles-upsert.toml", &saved_text(&store));

    // Upsert again under the same name replaces the record in place.
    store
        .upsert_profile(ProviderProfile {
            model: Some("claude-synthetic-model-2".into()),
            ..profile("work", "claude", keychain_ref("profile.work"))
        })
        .unwrap();
    store.rename_profile("work", "work-renamed").unwrap();
    store.save().unwrap();
    check_or_record_text("settings-profiles-rename.toml", &saved_text(&store));

    store.remove_profile("grok-env").unwrap();
    store.save().unwrap();
    check_or_record_text("settings-profiles-remove.toml", &saved_text(&store));

    let errors = json!({
        "renameToExisting": store.rename_profile("work-renamed", "login").unwrap_err().to_string(),
        "renameUnknown": store.rename_profile("nope", "other").unwrap_err().to_string(),
        "removeUnknown": store.remove_profile("nope").unwrap_err().to_string(),
        "nameWithSpace": store.upsert_profile(profile("has space", "claude", SecretReference::ProviderLogin)).unwrap_err().to_string(),
        "secretLookingName": store.upsert_profile(profile("sk-live", "claude", SecretReference::ProviderLogin)).unwrap_err().to_string(),
        "envVarValueNotName": store.upsert_profile(profile("bad-env", "claude", env_ref("not a name"))).unwrap_err().to_string(),
        "keychainTokenEquals": store.upsert_profile(profile("bad-kc", "claude", keychain_ref("token=abc"))).unwrap_err().to_string(),
        "baseUrlNotHttp": store.upsert_profile(ProviderProfile { base_url: Some("ftp://example.invalid".into()), ..profile("ftp", "claude", SecretReference::ProviderLogin) }).unwrap_err().to_string(),
        "unknownProvider": store.upsert_profile(profile("x", "notaharness", SecretReference::ProviderLogin)).unwrap_err().to_string(),
        "workspaceProfileWrongProvider": store.set_workspace_default_profile(WS_BETA, "grok", "login").unwrap_err().to_string(),
        "workspaceProfileUnknown": store.set_workspace_default_profile(WS_BETA, "claude", "nope").unwrap_err().to_string(),
        "profiles": store.list_profiles(),
    });
    check_or_record(AREA, "profile-errors.json", &errors);
}

#[test]
fn settings_retention_days() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store.set_retention_days(Some(30)).unwrap();
    store.set_workspace_retention_days(WS_ALPHA, 7).unwrap();
    store.save().unwrap();
    check_or_record_text("settings-retention-days.toml", &saved_text(&store));

    store.set_retention_days(None).unwrap();
    store
        .reset_workspace_field(WS_ALPHA, SettingsField::RetentionDays)
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-retention-days-cleared.toml", &saved_text(&store));
}

#[test]
fn settings_workspace_defaults() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store
        .upsert_profile(profile("work", "claude", keychain_ref("profile.work")))
        .unwrap();
    store.set_default_workspace(Some(WS_ALPHA)).unwrap();
    store.set_default_session(Some("session-global")).unwrap();
    store
        .set_workspace_default_session(WS_BETA, Some("session-beta"))
        .unwrap();
    store.set_workspace_backup_retention(WS_BETA, 5).unwrap();
    store
        .set_workspace_default_profile(WS_BETA, "claude", "work")
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-workspace-defaults.toml", &saved_text(&store));

    store
        .reset_workspace_default_profile(WS_BETA, "claude")
        .unwrap();
    store
        .reset_workspace_field(WS_BETA, SettingsField::DefaultSession)
        .unwrap();
    store.set_default_workspace(None).unwrap();
    store.set_default_session(None).unwrap();
    store.save().unwrap();
    check_or_record_text(
        "settings-workspace-defaults-reset.toml",
        &saved_text(&store),
    );

    store
        .reset_workspace_field(WS_BETA, SettingsField::BackupRetention)
        .unwrap();
    store.save().unwrap();
    check_or_record_text(
        "settings-workspace-defaults-empty.toml",
        &saved_text(&store),
    );
}

#[test]
fn settings_harness_model_and_effort() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store
        .set_harness_default_model("claude", Some(" claude-synthetic-2 "))
        .unwrap();
    store
        .set_harness_default_effort("claude", Some("low"))
        .unwrap();
    store.set_harness_default_model("gemini", None).unwrap();
    store
        .set_harness_default_effort("opencode", Some(""))
        .unwrap();
    store
        .set_workspace_default_model(WS_ALPHA, "claude", "claude-ws-model")
        .unwrap();
    store
        .set_workspace_default_effort(WS_ALPHA, "claude", "max")
        .unwrap();
    store
        .set_workspace_default_model(WS_ALPHA, "grok", "grok-ws-model")
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-harness-model.toml", &saved_text(&store));

    store
        .reset_workspace_default_model(WS_ALPHA, "claude")
        .unwrap();
    store
        .reset_workspace_default_effort(WS_ALPHA, "claude")
        .unwrap();
    store.save().unwrap();
    check_or_record_text("settings-harness-model-reset.toml", &saved_text(&store));

    let effective = json!({
        "global": {
            "claude": store.effective_harness(None, "claude").unwrap(),
            "gemini": store.effective_harness(None, "gemini").unwrap(),
            "opencode": store.effective_harness(None, "opencode").unwrap(),
        },
        "workspace": {
            "claude": store.effective_harness(Some(WS_ALPHA), "claude").unwrap(),
            "grok": store.effective_harness(Some(WS_ALPHA), "grok").unwrap(),
        },
        "errors": {
            "emptyWorkspaceModel": store.set_workspace_default_model(WS_ALPHA, "claude", "  ").unwrap_err().to_string(),
            "emptyWorkspaceEffort": store.set_workspace_default_effort(WS_ALPHA, "claude", "").unwrap_err().to_string(),
            "unknownHarness": store.set_harness_default_model("notaharness", Some("m")).unwrap_err().to_string(),
        },
    });
    check_or_record(AREA, "harness-model.json", &effective);
}

#[test]
fn settings_embedding_provider() {
    let dir = tempfile::tempdir().unwrap();
    let mut store = SettingsStore::open(dir.path());
    store.set_embedding_provider(EmbeddingProvider::Openai);
    store.save().unwrap();
    check_or_record_text("settings-embedding-provider.toml", &saved_text(&store));
    let reloaded = SettingsStore::open(dir.path());
    assert_eq!(
        reloaded.snapshot().embedding_provider,
        EmbeddingProvider::Openai
    );
}

/// Confirm-wakes, auto-wake and agent budgets live in `hub.db`, not `settings.toml`:
/// the Tauri commands write `meta.wake_policy` and `agent_budgets` and never save
/// the settings file. Recorded as the composed snapshot the commands return.
#[test]
fn standing_policy() {
    let dir = tempfile::tempdir().unwrap();
    let hub = crate::HubStore::open(dir.path()).unwrap();
    let settings = SettingsStore::open(dir.path());
    let default_policy = hub.get_wake_policy().unwrap();

    let mut policy = hub.get_wake_policy().unwrap();
    policy.default_requires_human_gate = false;
    hub.set_wake_policy(&policy).unwrap();
    let after_confirm = hub.get_wake_policy().unwrap();
    let mut policy = hub.get_wake_policy().unwrap();
    policy.allow_auto_wake = false;
    hub.set_wake_policy(&policy).unwrap();
    let after_auto = hub.get_wake_policy().unwrap();

    hub.set_agent_budget("agent-beta", 10.5).unwrap();
    hub.set_agent_budget("agent-alpha", 25.0).unwrap();
    let budget_error = hub.set_agent_budget("agent-gamma", 0.0).unwrap_err();

    let conn = rusqlite::Connection::open(dir.path().join("hub.db")).unwrap();
    let meta_row: String = conn
        .query_row(
            "SELECT value FROM meta WHERE key = 'wake_policy'",
            [],
            |r| r.get(0),
        )
        .unwrap();

    // Two writes can land in the same clock tick, so `updated_at` is checked to be
    // RFC 3339 and then replaced by a fixed marker rather than numbered.
    let budgets: Vec<Value> = hub
        .list_agent_budgets()
        .unwrap()
        .into_iter()
        .map(|b| {
            assert!(chrono::DateTime::parse_from_rfc3339(&b.updated_at).is_ok());
            let mut row = serde_json::to_value(b).unwrap();
            row["updated_at"] = json!("<rfc3339>");
            row
        })
        .collect();

    let value = json!({
        "wakePolicyDefault": default_policy,
        "afterSetConfirmWakesFalse": after_confirm,
        "afterSetAllowAutoWakeFalse": after_auto,
        "metaWakePolicyRow": meta_row,
        "snapshot": {
            "confirm_wakes": after_auto.default_requires_human_gate,
            "allow_auto_wake": after_auto.allow_auto_wake,
            "orchestration": settings.effective(None).orchestration,
        },
        "agentBudgets": budgets,
        "budgetZeroLimitError": budget_error.to_string(),
        "settingsTomlWritten": dir.path().join("settings.toml").exists(),
    });
    let value = normalizer_for(dir.path()).normalize(value);
    check_or_record(AREA, "standing-policy.json", &value);
}

/// A populated store, used for effective.json.
fn populated_store(dir: &Path) -> SettingsStore {
    let mut store = SettingsStore::open(dir);
    store.set_backup_retention(6).unwrap();
    store.set_default_workspace(Some(WS_ALPHA)).unwrap();
    store.set_default_session(Some("session-global")).unwrap();
    store.set_embedding_provider(EmbeddingProvider::Openai);
    store.set_retention_days(Some(90)).unwrap();
    store.set_confirm_broadcast(false).unwrap();
    store.set_tui_high_contrast(true).unwrap();
    store
        .upsert_profile(profile("work", "claude", keychain_ref("profile.work")))
        .unwrap();
    store
        .upsert_profile(profile("grok-env", "grok", env_ref("XAI_API_KEY")))
        .unwrap();
    store
        .set_harness_default_model("claude", Some("claude-global-model"))
        .unwrap();
    store.set_workspace_backup_retention(WS_ALPHA, 2).unwrap();
    store
        .set_workspace_default_session(WS_ALPHA, Some("session-alpha"))
        .unwrap();
    store
        .set_workspace_default_profile(WS_ALPHA, "claude", "work")
        .unwrap();
    store
        .set_workspace_default_model(WS_ALPHA, "grok", "grok-ws-model")
        .unwrap();
    store
        .set_workspace_default_effort(WS_ALPHA, "claude", "high")
        .unwrap();
    store.set_workspace_retention_days(WS_ALPHA, 14).unwrap();
    store
        .set_workspace_confirm_broadcast(WS_ALPHA, true)
        .unwrap();
    store
        .set_workspace_sandbox_strictness(WS_ALPHA, SandboxStrictness::Strict)
        .unwrap();
    store.save().unwrap();
    store
}

#[test]
fn settings_effective() {
    let dir = tempfile::tempdir().unwrap();
    let store = populated_store(dir.path());
    let reloaded = SettingsStore::open(dir.path());
    assert_eq!(reloaded.load().status, LoadStatus::Loaded);
    assert_eq!(reloaded.effective(None), store.effective(None));
    assert_eq!(
        reloaded.effective(Some(WS_ALPHA)),
        store.effective(Some(WS_ALPHA))
    );
    check_or_record_text("settings-effective-source.toml", &saved_text(&store));
    let value = json!({
        "source": "settings-effective-source.toml",
        "global": reloaded.effective(None),
        "workspace": reloaded.effective(Some(WS_ALPHA)),
        "unknownWorkspace": reloaded.effective(Some("/work/unknown")),
        "missingFile": SettingsStore::open(dir.path().join("empty")).effective(None),
    });
    check_or_record(AREA, "effective.json", &value);
}

// ---------------------------------------------------------------------------
// Load errors and round-trip behaviour
// ---------------------------------------------------------------------------

const VALID_HEAD: &str = "schema_version = 1\n\n[storage]\nbackup_retention = 3\n";

fn malformed_inputs() -> Vec<(&'static str, String)> {
    let with = |extra: &str| format!("{VALID_HEAD}\n{extra}");
    vec![
        ("empty_file", String::new()),
        (
            "bad_toml_unclosed_table",
            "schema_version = 1\n[storage\nbackup_retention = 3\n".into(),
        ),
        (
            "bad_toml_duplicate_key",
            "schema_version = 1\nschema_version = 1\n[storage]\nbackup_retention = 3\n".into(),
        ),
        (
            "missing_schema_version",
            "[storage]\nbackup_retention = 3\n".into(),
        ),
        (
            "schema_version_wrong_type",
            "schema_version = \"1\"\n[storage]\nbackup_retention = 3\n".into(),
        ),
        (
            "schema_version_unsupported",
            "schema_version = 2\n[storage]\nbackup_retention = 3\n".into(),
        ),
        ("missing_storage_table", "schema_version = 1\n".into()),
        (
            "storage_not_a_table",
            "schema_version = 1\nstorage = 3\n".into(),
        ),
        (
            "backup_retention_zero",
            "schema_version = 1\n[storage]\nbackup_retention = 0\n".into(),
        ),
        (
            "backup_retention_too_high",
            "schema_version = 1\n[storage]\nbackup_retention = 21\n".into(),
        ),
        (
            "backup_retention_negative",
            "schema_version = 1\n[storage]\nbackup_retention = -1\n".into(),
        ),
        (
            "backup_retention_float",
            "schema_version = 1\n[storage]\nbackup_retention = 3.0\n".into(),
        ),
        (
            "orchestration_bool_wrong_type",
            with("[orchestration]\nconfirm_broadcast = \"yes\"\n"),
        ),
        (
            "memory_recall_limit_zero",
            with("[orchestration]\nmemory_recall_limit = 0\n"),
        ),
        (
            "memory_recall_limit_over_u8",
            with("[orchestration]\nmemory_recall_limit = 300\n"),
        ),
        (
            "quota_interval_too_low",
            with("[orchestration]\nquota_auto_refresh_interval_secs = 5\n"),
        ),
        (
            "retention_days_zero",
            with("[orchestration]\nretention_days = 0\n"),
        ),
        (
            "sandbox_strictness_unknown",
            with("[orchestration]\nsandbox_strictness = \"paranoid\"\n"),
        ),
        (
            "link_suggestion_mode_unknown",
            with("[orchestration]\nlink_suggestion_mode = \"sometimes\"\n"),
        ),
        (
            "scorecard_visibility_unknown",
            with("[orchestration]\nscorecard_visibility = \"public\"\n"),
        ),
        (
            "embedding_provider_unknown",
            with("[memory]\nembedding_provider = \"cohere\"\n"),
        ),
        (
            "tui_bool_wrong_type",
            with("[tui]\nhigh_contrast = 1\n"),
        ),
        (
            "profile_unknown_secret_source",
            with("[[profile]]\nname = \"p\"\nprovider = \"claude\"\nsecret_source = \"plaintext\"\n"),
        ),
        (
            "profile_missing_secret_ref",
            with("[[profile]]\nname = \"p\"\nprovider = \"claude\"\nsecret_source = \"keychain\"\n"),
        ),
        (
            "profile_name_with_space",
            with("[[profile]]\nname = \"has space\"\nprovider = \"claude\"\nsecret_source = \"provider_login\"\n"),
        ),
        (
            "profile_base_url_not_http",
            with("[[profile]]\nname = \"p\"\nprovider = \"claude\"\nbase_url = \"ftp://example.invalid\"\nsecret_source = \"provider_login\"\n"),
        ),
        (
            "profile_duplicate_name",
            with("[[profile]]\nname = \"p\"\nprovider = \"claude\"\nsecret_source = \"provider_login\"\n\n[[profile]]\nname = \"p\"\nprovider = \"grok\"\nsecret_source = \"provider_login\"\n"),
        ),
        (
            "harness_unknown_id",
            with("[harness.notaharness]\nexecutable = \"x\"\n"),
        ),
        (
            "harness_shell_executable",
            with("[harness.claude]\nexecutable = \"claude; rm -rf /\"\n"),
        ),
        (
            "harness_relative_workdir",
            with("[harness.claude]\nexecutable = \"claude\"\nworkdir = \"relative/dir\"\n"),
        ),
        (
            "harness_missing_executable",
            with("[harness.claude]\ncapture_polling = false\n"),
        ),
        (
            "workspace_missing_path",
            with("[[workspace]]\nbackup_retention = 2\n"),
        ),
        (
            "workspace_duplicate_path",
            with("[[workspace]]\npath = \"/work/alpha\"\n\n[[workspace]]\npath = \"/work/alpha\"\n"),
        ),
        (
            "workspace_backup_retention_out_of_range",
            with("[[workspace]]\npath = \"/work/alpha\"\nbackup_retention = 50\n"),
        ),
        (
            "workspace_kimi_mode_unknown",
            with("[[workspace]]\npath = \"/work/alpha\"\nkimi_mode = \"turbo\"\n"),
        ),
        (
            "unknown_keys_are_accepted",
            with("future_top_level = \"kept\"\n\n[orchestration]\nfuture_flag = true\n\n[future_table]\nanswer = 42\n"),
        ),
        (
            "wrong_type_ignored_default_session",
            with("[general]\ndefault_session = 5\n"),
        ),
        (
            "wrong_type_ignored_capture_polling",
            with("[harness.claude]\nexecutable = \"claude\"\ncapture_polling = \"no\"\n"),
        ),
    ]
}

#[test]
fn settings_load_errors() {
    let mut cases = Vec::new();
    for (name, input) in malformed_inputs() {
        let dir = tempfile::tempdir().unwrap();
        std::fs::write(dir.path().join("settings.toml"), &input).unwrap();
        let mut store = SettingsStore::open(dir.path());
        let status = status_json(&store.load().status);
        let save = match store.save() {
            Ok(()) => json!({ "ok": true }),
            Err(err) => json!({ "ok": false, "error": err.to_string() }),
        };
        let after = std::fs::read_to_string(dir.path().join("settings.toml")).unwrap();
        let mut n = normalizer_for(dir.path());
        cases.push(n.normalize(json!({
            "name": name,
            "input": input,
            "load": status,
            "save": save,
            "fileUnchangedBySave": after == input,
            "afterSave": (after != input).then_some(after),
        })));
    }

    // settings.toml that cannot be read at all (a directory).
    let dir = tempfile::tempdir().unwrap();
    std::fs::create_dir(dir.path().join("settings.toml")).unwrap();
    let mut store = SettingsStore::open(dir.path());
    let status = status_json(&store.load().status);
    let save_error = store.save().unwrap_err().to_string();
    let mut n = normalizer_for(dir.path());
    cases.push(n.normalize(json!({
        "name": "unreadable_is_a_directory",
        "input": null,
        "load": status,
        "save": { "ok": false, "error": save_error },
    })));

    // Recovery: quarantine the broken file, then write defaults.
    let dir = tempfile::tempdir().unwrap();
    let broken = "schema_version = 1\n[storage\n";
    std::fs::write(dir.path().join("settings.toml"), broken).unwrap();
    let mut store = SettingsStore::open(dir.path());
    let quarantined = store.quarantine_invalid_and_save().unwrap();
    let qname = quarantined.file_name().unwrap().to_string_lossy();
    let stamp = qname.trim_start_matches("settings.toml.invalid.");
    let stamp_ok = stamp.len() == 16
        && stamp.as_bytes()[8] == b'T'
        && stamp.ends_with('Z')
        && stamp[..8].bytes().all(|b| b.is_ascii_digit())
        && stamp[9..15].bytes().all(|b| b.is_ascii_digit());
    assert!(stamp_ok, "quarantine stamp {stamp}");
    let fresh_dir = tempfile::tempdir().unwrap();
    let mut fresh = SettingsStore::open(fresh_dir.path());
    fresh.save().unwrap();
    let quarantine = json!({
        "input": broken,
        "quarantineName": "settings.toml.invalid.<YYYYMMDDTHHMMSSZ>",
        "quarantinedBytesPreserved": std::fs::read_to_string(&quarantined).unwrap() == broken,
        "newFileEqualsFreshDefault": saved_text(&store) == saved_text(&fresh),
        "statusAfter": status_json(&store.load().status),
        "quarantineOnLoadedFileError": SettingsStore::open(fresh_dir.path())
            .quarantine_invalid_and_save()
            .unwrap_err()
            .to_string(),
    });

    let value = json!({ "cases": cases, "quarantine": quarantine });
    check_or_record(AREA, "load-errors.json", &value);
}

const COMMENTED_INPUT: &str = r#"# Top-of-file comment kept by toml_edit.
schema_version = 1
future_top_level = "kept" # trailing comment

# Storage comment.
[storage]
backup_retention = 3 # inline note
future_storage_key = "kept"

[orchestration]
# Orchestration comment.
confirm_broadcast = true
future_flag = true

[future_table]
answer = 42

[harness.claude]
# Harness comment.
executable = "claude"
future_harness_key = "dropped?"

[[profile]]
# Profile comment.
name = "work"
provider = "claude"
secret_source = "provider_login"
future_profile_key = "dropped?"

[[workspace]]
# Workspace comment.
path = "/work/alpha"
backup_retention = 2
future_workspace_key = "dropped?"
"#;

#[test]
fn settings_comments_and_unknown_keys() {
    let dir = tempfile::tempdir().unwrap();
    std::fs::write(dir.path().join("settings.toml"), COMMENTED_INPUT).unwrap();
    let mut store = SettingsStore::open(dir.path());
    assert_eq!(store.load().status, LoadStatus::Loaded);
    store.set_backup_retention(4).unwrap();
    store.save().unwrap();
    let after = saved_text(&store);
    check_or_record_text("settings-comments-input.toml", COMMENTED_INPUT);
    check_or_record_text("settings-comments-after-save.toml", &after);

    // One backup of the previous file per save of a loaded file.
    let backups = store.list_backups().unwrap();
    let backup_matches_input = backups
        .first()
        .map(|p| std::fs::read_to_string(p).unwrap() == COMMENTED_INPUT)
        .unwrap_or(false);

    let survives = |needle: &str| after.contains(needle);
    let value = json!({
        "input": "settings-comments-input.toml",
        "afterSave": "settings-comments-after-save.toml",
        "change": "set_backup_retention(4) then save()",
        "survives": {
            "topOfFileComment": survives("# Top-of-file comment"),
            "trailingCommentOnUnknownKey": survives("# trailing comment"),
            "storageTableComment": survives("# Storage comment."),
            "inlineCommentOnRewrittenValue": survives("# inline note"),
            "orchestrationComment": survives("# Orchestration comment."),
            "harnessComment": survives("# Harness comment."),
            "profileComment": survives("# Profile comment."),
            "workspaceComment": survives("# Workspace comment."),
            "unknownTopLevelKey": survives("future_top_level"),
            "unknownStorageKey": survives("future_storage_key"),
            "unknownOrchestrationKey": survives("future_flag"),
            "unknownTable": survives("[future_table]"),
            "unknownHarnessKey": survives("future_harness_key"),
            "unknownProfileKey": survives("future_profile_key"),
            "unknownWorkspaceKey": survives("future_workspace_key"),
        },
        "backupCount": backups.len(),
        "backupNamePattern": "settings-backups/settings-<YYYYMMDDTHHMMSS><mmm>Z.toml",
        "backupMatchesPreviousFile": backup_matches_input,
    });
    check_or_record(AREA, "round-trip.json", &value);
}
