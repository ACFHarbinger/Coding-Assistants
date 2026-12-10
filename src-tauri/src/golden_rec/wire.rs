//! Golden recorder, lane P1 unit `wire` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/wire/.
//!
//! * `tcp-messages.json`: the serde JSON line of every `ClientRequest` and
//!   `ServerResponse` variant (synthetic values, exact wire key order).
//! * `tcp-auth.json`: `tcp_auth::authorize` decisions, every `RejectReason` with its
//!   string and audit JSON, the rejection line the client sees, and how the
//!   pairing token is resolved (vault wins over env).
//! * `tcp-session.json`: scripted line sessions over a real loopback socket. The
//!   production `handle_client` / `dispatch_client_line` need a Wry `AppHandle`, and
//!   the crate does not enable tauri's mock runtime, so the per-line dispatch is a
//!   faithful copy of `dispatch_client_line` for the offline variants. It calls the
//!   same building blocks: `hub::secret::resolve`, `tcp_auth::authorize`,
//!   `tcp_auth::record_reject`, `open_store`, `list_wakes`, `set_wake_status_via`,
//!   `list_agents`, `resolve_desktop_workspace` and `list_agent_resources`.
//! * `a2a.json`: the public agent card and JSON-RPC exchanges against the real
//!   `A2aServer` bound to 127.0.0.1 port 0, plus the fail-closed route with no
//!   server token (via `route_request`).

use crate::server::a2a::{self, A2aServer, CARD_PATH, DEFAULT_BIND};
use crate::server::tcp_auth::{self, RejectReason};
use crate::server::tcp_server::{ClientRequest, ServerResponse};
use hub::golden::{check_or_record, Normalizer};
use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::Path;

const AREA: &str = "wire";
const TEST_TOKEN: &str = "golden-test-pairing-token";
const ENV_VARS: [&str; 3] = ["CA_HOME", "CA_SECRET_BACKEND", tcp_auth::TOKEN_VAULT_KEY];

// ---------------------------------------------------------------------------
// Shared helpers
// ---------------------------------------------------------------------------

/// Holds the crate-wide `CA_HOME` lock and restores the env vars it touches.
struct EnvGuard {
    saved: Vec<(&'static str, Option<std::ffi::OsString>)>,
    _lock: std::sync::MutexGuard<'static, ()>,
}

impl EnvGuard {
    /// Temp hub home, file vault (never the OS keyring), and a test pairing token.
    fn hub(home: &Path, token: Option<&str>) -> Self {
        let lock = crate::commands::commands::tests::CA_HOME_ENV_LOCK
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        let saved = ENV_VARS
            .iter()
            .map(|name| (*name, std::env::var_os(name)))
            .collect();
        std::env::set_var("CA_HOME", home);
        std::env::set_var("CA_SECRET_BACKEND", "file");
        set_token_env(token);
        Self { saved, _lock: lock }
    }
}

impl Drop for EnvGuard {
    fn drop(&mut self) {
        for (name, value) in &self.saved {
            match value {
                Some(value) => std::env::set_var(name, value),
                None => std::env::remove_var(name),
            }
        }
    }
}

fn set_token_env(token: Option<&str>) {
    match token {
        Some(token) => std::env::set_var(tcp_auth::TOKEN_VAULT_KEY, token),
        None => std::env::remove_var(tcp_auth::TOKEN_VAULT_KEY),
    }
}

/// Pairs of (raw, normalized) leaf strings, walking two same-shaped values.
fn changed_strings(raw: &Value, norm: &Value, out: &mut Vec<(String, String)>) {
    match (raw, norm) {
        (Value::String(a), Value::String(b)) if a != b => out.push((a.clone(), b.clone())),
        (Value::Array(a), Value::Array(b)) => {
            for (x, y) in a.iter().zip(b) {
                changed_strings(x, y, out);
            }
        }
        (Value::Object(a), Value::Object(b)) => {
            for (x, y) in a.values().zip(b.values()) {
                changed_strings(x, y, out);
            }
        }
        _ => {}
    }
}

/// Normalize a JSON wire line while keeping its exact key order: the parsed value
/// goes through the normalizer and each changed string is swapped in the raw text.
fn normalize_line(n: &mut Normalizer, line: &str) -> (String, Value) {
    let raw: Value = serde_json::from_str(line).expect("wire line is JSON");
    let norm = n.normalize(raw.clone());
    let mut pairs = Vec::new();
    changed_strings(&raw, &norm, &mut pairs);
    let mut text = line.to_string();
    for (from, to) in pairs {
        let from = serde_json::to_string(&Value::String(from)).unwrap();
        let to = serde_json::to_string(&Value::String(to)).unwrap();
        text = text.replace(&from, &to);
    }
    (text, norm)
}

fn line_of<T: serde::Serialize>(value: &T) -> String {
    serde_json::to_string(value).expect("wire types serialize")
}

// ---------------------------------------------------------------------------
// TCP: serde shapes
// ---------------------------------------------------------------------------

fn sample_agent_config() -> Value {
    json!({
        "roles": [{
            "name": "Developer",
            "config": {
                "provider": "opencode",
                "model": "big-pickle",
                "endpoint": null,
                "endpoint_state": "connected",
                "prompt_file": ".agent/prompts/dev.md",
                "rule_file": null,
                "workflow_file": null,
                "skill_file": null
            }
        }],
        "work_dir": "/workspace/demo",
        "mcp_config": "",
        "auto_consolidate_memories": false,
        "auto_consolidation_min_clusters": 2,
        "auto_consolidation_cooldown_minutes": 60
    })
}

fn client_samples() -> Vec<(&'static str, ClientRequest)> {
    let config = serde_json::from_value(sample_agent_config()).expect("AgentConfig");
    vec![
        (
            "Authenticate",
            ClientRequest::Authenticate {
                token: TEST_TOKEN.into(),
            },
        ),
        ("GetModels", ClientRequest::GetModels),
        (
            "StartTask",
            ClientRequest::StartTask {
                config,
                task: "Add a unit test".into(),
            },
        ),
        ("CancelTask", ClientRequest::CancelTask),
        (
            "SubmitInput",
            ClientRequest::SubmitInput {
                input: "yes, continue".into(),
            },
        ),
        ("GetStatus", ClientRequest::GetStatus),
        ("GetPendingWakes", ClientRequest::GetPendingWakes),
        (
            "ResolveWake",
            ClientRequest::ResolveWake {
                wake_id: "11111111-2222-4333-8444-555555555555".into(),
                approve: true,
            },
        ),
        ("GetAgentCards", ClientRequest::GetAgentCards),
        ("GetAgentResources", ClientRequest::GetAgentResources),
    ]
}

fn server_samples() -> Vec<(&'static str, ServerResponse)> {
    let wake: hub::WakeRecord = serde_json::from_value(json!({
        "id": "11111111-2222-4333-8444-555555555555",
        "target_agent": "dev",
        "message_id": null,
        "reason": "review requested",
        "status": "pending",
        "requires_human_gate": true,
        "created_at": "2026-01-02T03:04:05.000000006+00:00"
    }))
    .expect("WakeRecord");
    let agent: hub::AgentRecord = serde_json::from_value(json!({
        "id": "dev",
        "display_name": "Dev",
        "created_at": "2026-01-02T03:04:05.000000006+00:00",
        "card_json": "{\"name\":\"dev\",\"description\":\"Writes code\",\"specializations\":[\"rust\"]}",
        "team_member": true
    }))
    .expect("AgentRecord");
    vec![
        (
            "ModelsList",
            // One provider only: HashMap key order is unspecified on the wire.
            ServerResponse::ModelsList {
                models: [(
                    "opencode".to_string(),
                    vec!["big-pickle".to_string(), "small-pickle".to_string()],
                )]
                .into_iter()
                .collect(),
            },
        ),
        ("TaskStarted", ServerResponse::TaskStarted),
        (
            "TaskEvent",
            ServerResponse::TaskEvent {
                source: "Developer".into(),
                event_type: "response".into(),
                content: "Wrote the test.".into(),
            },
        ),
        (
            "TaskComplete",
            ServerResponse::TaskComplete {
                result: "done".into(),
            },
        ),
        (
            "Status",
            ServerResponse::Status {
                running: true,
                message: "Connected".into(),
            },
        ),
        (
            "Error",
            ServerResponse::Error {
                message: "authentication required".into(),
            },
        ),
        (
            "PendingWakesList",
            ServerResponse::PendingWakesList { wakes: vec![wake] },
        ),
        (
            "WakeResolved",
            ServerResponse::WakeResolved {
                wake_id: "11111111-2222-4333-8444-555555555555".into(),
            },
        ),
        (
            "AgentCardsList",
            ServerResponse::AgentCardsList { cards: vec![agent] },
        ),
        (
            "AgentResourcesList",
            ServerResponse::AgentResourcesList {
                work_dir: "/workspace/demo".into(),
                prompts: vec![".agent/prompts/dev.md".into()],
                rules: vec![".agent/rules/style.md".into()],
                workflows: vec![],
                skills: vec![".agent/skills/review.md".into()],
            },
        ),
    ]
}

#[test]
fn tcp_messages() {
    let client: Vec<Value> = client_samples()
        .into_iter()
        .map(|(variant, request)| {
            let line = line_of(&request);
            json!({"variant": variant, "line": line, "value": serde_json::from_str::<Value>(&line).unwrap()})
        })
        .collect();
    let server: Vec<Value> = server_samples()
        .into_iter()
        .map(|(variant, response)| {
            let line = line_of(&response);
            json!({"variant": variant, "line": line, "value": serde_json::from_str::<Value>(&line).unwrap()})
        })
        .collect();
    // Lenient decoding: serde defaults fill omitted AgentConfig / ModelConfig fields.
    let minimal = r#"{"type":"StartTask","config":{"roles":[{"name":"Developer","config":{"provider":"opencode","model":"big-pickle","endpoint":null,"prompt_file":null,"rule_file":null,"workflow_file":null}}],"work_dir":"/workspace/demo","mcp_config":""},"task":"t"}"#;
    let decoded: ClientRequest = serde_json::from_str(minimal).expect("minimal StartTask");
    let rejected: Vec<Value> = [
        r#"{"type":"Bogus"}"#,
        r#"{"type":"ResolveWake","wake_id":"w"}"#,
        r#"{"token":"no type tag"}"#,
        "not json",
    ]
    .iter()
    .map(|line| {
        let error = serde_json::from_str::<ClientRequest>(line)
            .err()
            .expect("line must not decode");
        json!({"line": line, "serde_error": error.to_string()})
    })
    .collect();
    check_or_record(
        AREA,
        "tcp-messages.json",
        &json!({
            "framing": "one JSON object per line, '\\n' terminated, tagged by \"type\" (serde internally tagged enum)",
            "client_requests": client,
            "server_responses": server,
            "decode_defaults": {"input": minimal, "reencoded": line_of(&decoded)},
            "undecodable_client_lines": rejected,
        }),
    );
}

// ---------------------------------------------------------------------------
// TCP: authentication
// ---------------------------------------------------------------------------

fn reject_reason_name(reason: RejectReason) -> &'static str {
    match reason {
        RejectReason::NoServerToken => "NoServerToken",
        RejectReason::MissingPresented => "MissingPresented",
        RejectReason::Mismatch => "Mismatch",
        RejectReason::UnauthenticatedCommand => "UnauthenticatedCommand",
    }
}

fn authorize_json(expected: Option<&str>, presented: Option<&str>) -> Value {
    match tcp_auth::authorize(expected, presented) {
        Ok(()) => json!("ok"),
        Err(reason) => json!({"rejected": reason.as_str()}),
    }
}

#[test]
fn tcp_auth() {
    let reasons: Vec<Value> = [
        RejectReason::NoServerToken,
        RejectReason::MissingPresented,
        RejectReason::Mismatch,
        RejectReason::UnauthenticatedCommand,
    ]
    .into_iter()
    .map(|reason| {
        let audit = tcp_auth::audit_process_json("203.0.113.7:40000", reason);
        json!({
            "variant": reject_reason_name(reason),
            "as_str": reason.as_str(),
            "audit_process_json": audit,
        })
    })
    .collect();
    let cases: Vec<Value> = [
        (None, Some("anything")),
        (Some(""), Some("anything")),
        (None, None),
        (Some("secret"), None),
        (Some("secret"), Some("")),
        (Some("secret"), Some("wrong")),
        (Some("secret"), Some("secre")),
        (Some("secret"), Some("secret ")),
        (Some("secret"), Some("Secret")),
        (Some("secret"), Some("secret")),
    ]
    .into_iter()
    .map(|(expected, presented)| {
        json!({
            "expected": expected,
            "presented": presented,
            "result": authorize_json(expected, presented),
        })
    })
    .collect();

    // Token resolution: `hub::secret::resolve` — the vault entry wins, env is the
    // fallback, empty values count as unset. File vault in a temp hub home only.
    let home = tempfile::tempdir().unwrap();
    let _env = EnvGuard::hub(home.path(), None);
    let mut resolution = Vec::new();
    let mut probe = |label: &str| {
        let expected = hub::secret::resolve(tcp_auth::TOKEN_VAULT_KEY);
        let expected = expected.as_ref().map(|s| s.expose());
        resolution.push(json!({
            "state": label,
            "source": hub::secret::resolved_source(tcp_auth::TOKEN_VAULT_KEY),
            "presented_env_token": authorize_json(expected, Some("env-token")),
            "presented_vault_token": authorize_json(expected, Some("vault-token")),
        }));
    };
    probe("nothing set");
    set_token_env(Some(""));
    probe("env var set to empty string");
    set_token_env(Some("env-token"));
    probe("env var only");
    hub::secret::set_secret(tcp_auth::TOKEN_VAULT_KEY, "vault-token").expect("file vault");
    probe("vault entry and env var");
    hub::secret::clear_secret(tcp_auth::TOKEN_VAULT_KEY).expect("file vault");
    probe("vault entry cleared, env var remains");

    check_or_record(
        AREA,
        "tcp-auth.json",
        &json!({
            "token_vault_key": tcp_auth::TOKEN_VAULT_KEY,
            "flow": [
                "Client connects; the connection starts unauthenticated.",
                "Client sends {\"type\":\"Authenticate\",\"token\":...}. The server resolves CA_TCP_AUTH_TOKEN (vault, then env) and compares in constant time.",
                "Success: server replies Status{running:true,message:\"Authenticated\"} and keeps the connection; broadcast TaskEvents now reach it.",
                "Any rejection: server writes an audit row (operation tcp.auth_rejected, path tcp/lan), replies Error{message:\"authentication required\"}, then closes the connection.",
                "Before auth, any non-Authenticate request or an undecodable line is rejected with reason unauthenticated_command.",
                "After auth, an undecodable line gets Error{message:\"Invalid request: <serde error>\"} and the connection stays open; Authenticate is re-checked each time it is sent."
            ],
            "rejection": {
                "response_line": line_of(&ServerResponse::Error { message: "authentication required".into() }),
                "connection_closed_after": true,
                "audit_operation": "tcp.auth_rejected",
                "audit_path": "tcp/lan",
                "message_is_the_same_for_every_reason": true,
            },
            "success_response_line": line_of(&ServerResponse::Status { running: true, message: "Authenticated".into() }),
            "reject_reasons": reasons,
            "authorize_cases": cases,
            "token_resolution": resolution,
        }),
    );
}

// ---------------------------------------------------------------------------
// TCP: scripted sessions (copy of dispatch_client_line, offline variants only)
// ---------------------------------------------------------------------------

/// Mirrors `tcp_server::dispatch_client_line` line for line.
fn dispatch_line(
    trimmed: &str,
    peer: SocketAddr,
    authenticated: bool,
) -> (ServerResponse, bool, bool) {
    let request = match serde_json::from_str::<ClientRequest>(trimmed) {
        Ok(request) => request,
        Err(_) if !authenticated => return reject(peer, RejectReason::UnauthenticatedCommand),
        Err(error) => {
            return (
                ServerResponse::Error {
                    message: format!("Invalid request: {error}"),
                },
                false,
                false,
            );
        }
    };
    match request {
        ClientRequest::Authenticate { token } => {
            let expected = hub::secret::resolve(tcp_auth::TOKEN_VAULT_KEY);
            match tcp_auth::authorize(
                expected.as_ref().map(|secret| secret.expose()),
                Some(&token),
            ) {
                Ok(()) => (
                    ServerResponse::Status {
                        running: true,
                        message: "Authenticated".into(),
                    },
                    true,
                    false,
                ),
                Err(reason) => reject(peer, reason),
            }
        }
        _ if !authenticated => reject(peer, RejectReason::UnauthenticatedCommand),
        other => (handle_offline(other), false, false),
    }
}

/// Mirrors `tcp_server::reject_client`.
fn reject(peer: SocketAddr, reason: RejectReason) -> (ServerResponse, bool, bool) {
    tcp_auth::record_reject(&peer.to_string(), reason);
    (
        ServerResponse::Error {
            message: "authentication required".into(),
        },
        false,
        true,
    )
}

/// Mirrors the offline arms of `tcp_server::handle_request`.
fn handle_offline(request: ClientRequest) -> ServerResponse {
    use crate::commands::commands::store::open_store;
    let error = |e: String| ServerResponse::Error { message: e };
    match request {
        ClientRequest::GetStatus => ServerResponse::Status {
            running: true,
            message: "Connected".to_string(),
        },
        ClientRequest::GetPendingWakes => match open_store() {
            Ok(store) => match store.list_wakes(None, true) {
                Ok(wakes) => ServerResponse::PendingWakesList { wakes },
                Err(e) => error(e.to_string()),
            },
            Err(e) => error(e),
        },
        ClientRequest::ResolveWake { wake_id, approve } => match open_store() {
            Ok(store) => {
                let status = if approve {
                    hub::WakeStatus::Delivered
                } else {
                    hub::WakeStatus::Cancelled
                };
                match store.set_wake_status_via(&wake_id, status, "tcp") {
                    Ok(_) => ServerResponse::WakeResolved { wake_id },
                    Err(e) => error(e.to_string()),
                }
            }
            Err(e) => error(e),
        },
        ClientRequest::GetAgentCards => match open_store() {
            Ok(store) => match store.list_agents() {
                Ok(cards) => ServerResponse::AgentCardsList { cards },
                Err(e) => error(e.to_string()),
            },
            Err(e) => error(e),
        },
        ClientRequest::GetAgentResources => {
            let work_dir = crate::core::agent_resources::resolve_desktop_workspace();
            let resources = crate::core::agent_resources::list_agent_resources(&work_dir);
            ServerResponse::AgentResourcesList {
                work_dir,
                prompts: resources.prompts,
                rules: resources.rules,
                workflows: resources.workflows,
                skills: resources.skills,
            }
        }
        _ => panic!("variant needs a Tauri AppHandle and is not driven offline"),
    }
}

/// One-connection line server (framing as in `handle_client`, without broadcasts).
fn serve_one(listener: &TcpListener) {
    let (stream, peer) = listener.accept().expect("accept");
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut writer = stream;
    let mut authenticated = false;
    let mut line = String::new();
    loop {
        line.clear();
        match reader.read_line(&mut line) {
            Ok(0) | Err(_) => break,
            Ok(_) => {}
        }
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let (response, grant, drop_after) = dispatch_line(trimmed, peer, authenticated);
        if grant {
            authenticated = true;
        }
        let json = serde_json::to_string(&response).unwrap();
        if writer.write_all(format!("{json}\n").as_bytes()).is_err() {
            break;
        }
        if drop_after {
            break;
        }
    }
}

/// Run one scripted session; returns its transcript.
fn run_session(n: &mut Normalizer, name: &str, lines: &[String]) -> Value {
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind loopback");
    let addr = listener.local_addr().unwrap();
    let server = std::thread::spawn(move || serve_one(&listener));
    let stream = TcpStream::connect(addr).expect("connect");
    stream
        .set_read_timeout(Some(std::time::Duration::from_secs(10)))
        .unwrap();
    let peer = stream.local_addr().unwrap().to_string();
    n.add_path(peer, "<peer>");
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut writer = stream;
    let mut exchanges = Vec::new();
    let mut closed = false;
    for request in lines {
        writer
            .write_all(format!("{request}\n").as_bytes())
            .expect("send");
        // Wake ids in request lines are run-specific; JSON lines are normalized
        // like the replies, other lines are kept verbatim.
        let shown = if serde_json::from_str::<Value>(request).is_ok() {
            normalize_line(n, request).0
        } else {
            request.clone()
        };
        if request.trim().is_empty() {
            exchanges.push(json!({"request": shown, "responses": []}));
            continue;
        }
        let mut reply = String::new();
        let read = reader.read_line(&mut reply).expect("read reply");
        assert!(read > 0, "server closed before replying to {request}");
        let (line, value) = normalize_line(n, reply.trim_end_matches('\n'));
        exchanges.push(json!({"request": shown, "responses": [line], "response_values": [value]}));
        let mut probe = String::new();
        // A rejected client is dropped right after its one reply.
        if matches!(value.get("message"), Some(m) if m == "authentication required") {
            closed = reader.read_line(&mut probe).map(|r| r == 0).unwrap_or(true);
            break;
        }
    }
    // `reader` holds a clone of the socket, so dropping `writer` alone would not
    // send EOF; shut the socket down so the server's read_line returns 0.
    let _ = writer.shutdown(std::net::Shutdown::Both);
    drop(writer);
    drop(reader);
    server.join().expect("session thread");
    json!({"name": name, "exchanges": exchanges, "closed_by_server": closed})
}

#[test]
fn tcp_session() {
    let home = tempfile::tempdir().unwrap();
    let workspace = tempfile::tempdir().unwrap();
    let _env = EnvGuard::hub(home.path(), Some(TEST_TOKEN));
    let mut n = Normalizer::new();
    n.add_path(home.path().display().to_string(), "<ca_home>");
    n.add_path(workspace.path().display().to_string(), "<workspace>");

    // Seed: two pending human-gated wakes, a teamed agent with a card, a workspace
    // with .agent resources, and the default workspace setting that points at it.
    let store = hub::HubStore::open(home.path()).unwrap();
    store.upsert_agent("dev", "Dev").unwrap();
    store
        .upsert_agent_card(
            "dev",
            &hub::AgentCard {
                name: "dev".into(),
                description: "Writes code".into(),
                specializations: vec!["rust".into()],
                input_schema: None,
                output_format: None,
            },
        )
        .unwrap();
    store.set_team_member("dev", true).unwrap();
    let approve = store
        .request_wake("dev", Some("review requested"), None, true)
        .unwrap();
    let deny = store
        .request_wake("reviewer", Some("second opinion"), None, true)
        .unwrap();
    for (dir, file) in [
        ("prompts", "dev.md"),
        ("prompts", "planner.md"),
        ("rules", "style.md"),
        ("skills", "review.md"),
    ] {
        let path = workspace.path().join(".agent").join(dir);
        std::fs::create_dir_all(&path).unwrap();
        std::fs::write(path.join(file), "synthetic\n").unwrap();
    }
    let mut settings = hub::SettingsStore::open(home.path());
    settings
        .set_default_workspace(Some(&workspace.path().display().to_string()))
        .unwrap();
    settings.save().unwrap();

    let auth = |token: &str| {
        line_of(&ClientRequest::Authenticate {
            token: token.into(),
        })
    };
    let resolve = |id: &str, approve: bool| {
        line_of(&ClientRequest::ResolveWake {
            wake_id: id.into(),
            approve,
        })
    };
    let get = |r: ClientRequest| line_of(&r);
    let mut sessions = Vec::new();
    sessions.push(run_session(
        &mut n,
        "command before Authenticate is rejected (unauthenticated_command)",
        &[get(ClientRequest::GetStatus)],
    ));
    sessions.push(run_session(
        &mut n,
        "undecodable line before Authenticate is rejected (unauthenticated_command)",
        &["{not json".into()],
    ));
    sessions.push(run_session(
        &mut n,
        "wrong token is rejected (mismatch)",
        &[auth("wrong-token")],
    ));
    sessions.push(run_session(
        &mut n,
        "empty token is rejected (missing_presented)",
        &[auth("")],
    ));
    sessions.push(run_session(
        &mut n,
        "authenticated session",
        &[
            auth(TEST_TOKEN),
            get(ClientRequest::GetStatus),
            String::new(),
            get(ClientRequest::GetPendingWakes),
            resolve(&approve.id, true),
            resolve(&deny.id, false),
            resolve(&approve.id, true),
            resolve("00000000-0000-4000-8000-000000000000", true),
            get(ClientRequest::GetPendingWakes),
            get(ClientRequest::GetAgentCards),
            get(ClientRequest::GetAgentResources),
            "{not json".into(),
            r#"{"type":"Bogus"}"#.into(),
            auth(TEST_TOKEN),
            "  {\"type\":\"GetStatus\"}  ".into(),
        ],
    ));
    set_token_env(None);
    sessions.push(run_session(
        &mut n,
        "no server token configured: even a correct-looking token is rejected (no_server_token)",
        &[auth(TEST_TOKEN)],
    ));
    set_token_env(Some(TEST_TOKEN));

    // Audit rows written by the rejections and the human-gated wake resolutions.
    let audit: Vec<Value> = store
        .list_audit_events(false)
        .unwrap()
        .into_iter()
        .filter(|e| e.operation == "tcp.auth_rejected" || e.operation == "wake.resolved")
        .map(|e| {
            let process: Value = serde_json::from_str(&e.process_json).unwrap();
            n.normalize(json!({
                "operation": e.operation,
                "path": e.path,
                "process": process,
                "status": e.status,
            }))
        })
        .collect();
    let wakes_after: Vec<Value> = store
        .list_wakes(None, false)
        .unwrap()
        .into_iter()
        .map(|w| n.normalize(json!({"id": w.id, "status": w.status})))
        .collect();

    check_or_record(
        AREA,
        "tcp-session.json",
        &json!({
            "driver": "Loopback socket with a copy of dispatch_client_line (offline variants); the production handler needs a Wry AppHandle.",
            "pairing_token": TEST_TOKEN,
            "sessions": sessions,
            "audit_rows": audit,
            "wake_statuses_after": wakes_after,
            "not_driven_hand_transcribed": {
                "note": "Copied by hand from tcp_server::handle_request; these arms need a Wry AppHandle and were NOT executed here.",
                "GetModels": [
                    "ModelsList{models}: each LLMClient::list_models line 'provider/model' -> models[lowercase(provider)] += model; a line without '/' goes under \"opencode\"",
                    line_of(&ServerResponse::Error { message: "Failed to get models: <error>".into() }),
                ],
                "StartTask": [
                    "emits Tauri event android-task-request {config, task}; config.work_dir is replaced by resolve_desktop_workspace(); runs run_agent_task",
                    line_of(&ServerResponse::TaskComplete { result: "<outcome.result>".into() }),
                    line_of(&ServerResponse::Error { message: "<run_agent_task error>".into() }),
                ],
                "CancelTask": [
                    "emits Tauri event android-cancel-request",
                    line_of(&ServerResponse::Status { running: false, message: "Cancel request sent".into() }),
                ],
                "SubmitInput": [
                    "emits Tauri event android-input {input}",
                    line_of(&ServerResponse::Status { running: true, message: "Input submitted".into() }),
                ],
                "Authenticate_inside_handle_request": line_of(&ServerResponse::Error { message: "authentication required".into() }),
                "broadcast": "TaskEvent lines from the in-process bus are written to a connection only after it authenticated",
            },
        }),
    );
}

// ---------------------------------------------------------------------------
// A2A
// ---------------------------------------------------------------------------

struct HttpReply {
    status_line: String,
    headers: Vec<(String, String)>,
    body: String,
}

fn parse_reply(raw: &str) -> HttpReply {
    let (head, body) = raw.split_once("\r\n\r\n").expect("HTTP head");
    let mut lines = head.split("\r\n");
    let status_line = lines.next().unwrap().to_string();
    let headers = lines
        .filter_map(|l| l.split_once(':'))
        .map(|(k, v)| (k.trim().to_string(), v.trim().to_string()))
        .collect();
    HttpReply {
        status_line,
        headers,
        body: body.to_string(),
    }
}

fn reply_json(n: &mut Normalizer, reply: &HttpReply) -> Value {
    let mut headers = serde_json::Map::new();
    let mut length_ok = None;
    for (k, v) in &reply.headers {
        if k.eq_ignore_ascii_case("content-length") {
            length_ok = Some(v.parse::<usize>().ok() == Some(reply.body.len()));
        } else {
            headers.insert(k.clone(), json!(v));
        }
    }
    let body = match serde_json::from_str::<Value>(&reply.body) {
        Ok(value) => value,
        Err(_) => json!({"raw": reply.body}),
    };
    let mut body = n.normalize(body);
    if body.get("version").is_some() && body.get("skills").is_some() {
        body["version"] = json!("<pkg_version>");
    }
    json!({
        "status_line": reply.status_line,
        "headers": Value::Object(headers),
        "content_length_matches_body": length_ok,
        "body": body,
    })
}

fn http_exchange(
    addr: &str,
    method: &str,
    path: &str,
    headers: &[(&str, &str)],
    body: &str,
) -> String {
    let mut raw = format!("{method} {path} HTTP/1.1\r\nHost: {addr}\r\n");
    for (k, v) in headers {
        raw.push_str(&format!("{k}: {v}\r\n"));
    }
    raw.push_str(&format!(
        "Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    ));
    let mut stream = TcpStream::connect(addr).expect("connect A2A");
    stream
        .set_read_timeout(Some(std::time::Duration::from_secs(10)))
        .unwrap();
    stream.write_all(raw.as_bytes()).unwrap();
    let mut reply = String::new();
    stream.read_to_string(&mut reply).unwrap();
    reply
}

struct A2aRun<'a> {
    addr: String,
    n: &'a mut Normalizer,
    exchanges: Vec<Value>,
}

impl A2aRun<'_> {
    fn call(
        &mut self,
        name: &str,
        method: &str,
        path: &str,
        auth: Option<&str>,
        body: &str,
    ) -> Value {
        let header;
        let mut headers: Vec<(&str, &str)> = Vec::new();
        if method == "POST" {
            headers.push(("Content-Type", "application/json"));
        }
        if let Some(auth) = auth {
            header = auth.to_string();
            headers.push(("Authorization", header.as_str()));
        }
        let raw = http_exchange(&self.addr, method, path, &headers, body);
        let reply = parse_reply(&raw);
        let parsed: Value = serde_json::from_str(&reply.body).unwrap_or(Value::Null);
        let request_body = match serde_json::from_str::<Value>(body) {
            Ok(value) => self.n.normalize(value),
            Err(_) => json!({"raw": body}),
        };
        let mut request_headers: Vec<Value> = vec![json!(["Host", "<addr>"])];
        request_headers.extend(headers.iter().map(|(k, v)| json!([k, v])));
        request_headers.push(json!(["Content-Length", "<len(body)>"]));
        request_headers.push(json!(["Connection", "close"]));
        let response = reply_json(self.n, &reply);
        self.exchanges.push(json!({
            "name": name,
            "request": {"method": method, "path": path, "headers": request_headers, "body": request_body},
            "response": response,
        }));
        parsed
    }

    fn rpc(&mut self, name: &str, method: &str, params: Value, id: Value) -> Value {
        let body =
            json!({"jsonrpc": "2.0", "id": id, "method": method, "params": params}).to_string();
        let bearer = format!("Bearer {TEST_TOKEN}");
        self.call(name, "POST", "/", Some(&bearer), &body)
    }
}

#[test]
fn a2a() {
    let home = tempfile::tempdir().unwrap();
    let _env = EnvGuard::hub(home.path(), Some(TEST_TOKEN));
    let mut n = Normalizer::new();
    n.add_path(home.path().display().to_string(), "<ca_home>");

    // a2a_tests.rs setup: a teamed agent with a card and an unteamed one.
    let store = hub::HubStore::open(home.path()).unwrap();
    store.upsert_agent("dev", "dev").unwrap();
    store
        .upsert_agent_card(
            "dev",
            &hub::AgentCard {
                name: "dev".into(),
                description: "Writes code".into(),
                specializations: vec!["rust".into()],
                input_schema: None,
                output_format: None,
            },
        )
        .unwrap();
    store.set_team_member("dev", true).unwrap();
    store.upsert_agent("ghost", "ghost").unwrap();

    let mut server = A2aServer::start(DEFAULT_BIND, 0).expect("bind 127.0.0.1:0");
    let addr = server.address().to_string();
    n.add_path(addr.clone(), "<addr>");
    let mut run = A2aRun {
        addr,
        n: &mut n,
        exchanges: Vec::new(),
    };

    let card = run.call("public agent card (no auth)", "GET", CARD_PATH, None, "");
    assert_eq!(card["name"], "Coding Assistants");

    // Core v1 methods.
    let sent = run.rpc(
        "message/send",
        "message/send",
        json!({
            "message": {"role": "user", "parts": [
                {"type": "text", "text": "hello remote"},
                {"type": "data", "data": {"ignored": true}},
                {"type": "text", "text": "second line"}
            ]},
            "metadata": {"ca_agent": "worker"},
        }),
        json!(1),
    );
    let task_id = sent["result"]["id"].as_str().expect("task id").to_string();
    run.rpc(
        "message/send with contextId",
        "message/send",
        json!({
            "message": {"role": "user", "parts": [{"type": "text", "text": "in a context"}]},
            "metadata": {"ca_agent": "worker"},
            "contextId": "ctx-golden",
        }),
        json!("req-2"),
    );
    run.rpc("tasks/get", "tasks/get", json!({"id": task_id}), json!(3));
    run.rpc(
        "tasks/get with contextId",
        "tasks/get",
        json!({"id": task_id, "contextId": "ctx-golden"}),
        json!(4),
    );

    // Push-notification config verbs (explicit config ids keep replies stable).
    let push_url = "http://127.0.0.1:9/hook";
    run.rpc(
        "tasks/pushNotificationConfig/set",
        "tasks/pushNotificationConfig/set",
        json!({"taskId": task_id, "pushNotificationConfig": {"id": "cfg-1", "url": push_url, "token": "echo-token-1"}}),
        json!(10),
    );
    run.rpc(
        "tasks/pushNotificationConfig/set with credentials (stored in the vault, never echoed)",
        "tasks/pushNotificationConfig/set",
        json!({"taskId": task_id, "pushNotificationConfig": {"id": "cfg-2", "url": push_url,
            "authentication": {"schemes": ["Bearer"], "credentials": "synthetic-webhook-credential"}}}),
        json!(11),
    );
    run.rpc(
        "tasks/pushNotificationConfig/get",
        "tasks/pushNotificationConfig/get",
        json!({"id": task_id, "pushNotificationConfigId": "cfg-1"}),
        json!(12),
    );
    run.rpc(
        "GetTaskPushNotificationConfig (v1.0 alias, resource name)",
        "GetTaskPushNotificationConfig",
        json!({"name": format!("tasks/{task_id}/pushNotificationConfigs/cfg-2")}),
        json!(13),
    );
    run.rpc(
        "tasks/pushNotificationConfig/list",
        "tasks/pushNotificationConfig/list",
        json!({"id": task_id}),
        json!(14),
    );
    run.rpc(
        "tasks/pushNotificationConfig/get without config id while two exist",
        "tasks/pushNotificationConfig/get",
        json!({"id": task_id}),
        json!(15),
    );
    run.rpc(
        "tasks/pushNotificationConfig/delete",
        "tasks/pushNotificationConfig/delete",
        json!({"id": task_id, "pushNotificationConfigId": "cfg-1"}),
        json!(16),
    );
    run.rpc(
        "DeleteTaskPushNotificationConfig (v1.0 alias)",
        "DeleteTaskPushNotificationConfig",
        json!({"name": format!("tasks/{task_id}/pushNotificationConfigs/cfg-2")}),
        json!(17),
    );
    run.rpc(
        "tasks/pushNotificationConfig/delete again (idempotent)",
        "tasks/pushNotificationConfig/delete",
        json!({"id": task_id, "pushNotificationConfigId": "cfg-1"}),
        json!(18),
    );
    run.rpc(
        "tasks/pushNotificationConfig/get after delete",
        "tasks/pushNotificationConfig/get",
        json!({"id": task_id, "pushNotificationConfigId": "cfg-1"}),
        json!(19),
    );
    run.rpc(
        "tasks/pushNotificationConfig/list empty",
        "tasks/pushNotificationConfig/list",
        json!({"id": task_id}),
        json!(20),
    );

    run.rpc(
        "tasks/cancel",
        "tasks/cancel",
        json!({"id": task_id}),
        json!(30),
    );
    run.rpc(
        "tasks/get after cancel",
        "tasks/get",
        json!({"id": task_id}),
        json!(31),
    );

    // Errors: auth.
    let send =
        json!({"jsonrpc": "2.0", "id": 40, "method": "tasks/get", "params": {"id": task_id}})
            .to_string();
    run.call("missing bearer", "POST", "/", None, &send);
    run.call(
        "wrong bearer",
        "POST",
        "/",
        Some("Bearer wrong-token"),
        &send,
    );
    run.call(
        "non-bearer scheme",
        "POST",
        "/",
        Some(&format!("Basic {TEST_TOKEN}")),
        &send,
    );
    run.call(
        "lowercase bearer is accepted",
        "POST",
        "/",
        Some(&format!("bearer {TEST_TOKEN}")),
        &send,
    );
    // Errors: envelope and routing.
    let bearer = format!("Bearer {TEST_TOKEN}");
    run.call("parse error", "POST", "/", Some(&bearer), "{not json");
    run.call(
        "envelope without method",
        "POST",
        "/",
        Some(&bearer),
        r#"{"jsonrpc":"2.0","id":41}"#,
    );
    run.call("unknown route", "GET", "/nope", None, "");
    run.call(
        "POST to the card path",
        "POST",
        CARD_PATH,
        Some(&bearer),
        "{}",
    );
    run.rpc("unknown method", "tasks/boo", json!({}), json!(42));
    // Errors: bad params.
    run.rpc(
        "message/send without metadata.ca_agent",
        "message/send",
        json!({"message": {"role": "user", "parts": [{"type": "text", "text": "hi"}]}}),
        json!(50),
    );
    run.rpc(
        "message/send without text parts",
        "message/send",
        json!({"message": {"role": "user", "parts": []}, "metadata": {"ca_agent": "w"}}),
        json!(51),
    );
    run.rpc("tasks/get without id", "tasks/get", json!({}), json!(52));
    run.rpc(
        "tasks/get unknown task",
        "tasks/get",
        json!({"id": "no-such-task"}),
        json!(53),
    );
    run.rpc(
        "tasks/cancel without id",
        "tasks/cancel",
        json!({}),
        json!(54),
    );
    run.rpc(
        "tasks/cancel unknown task",
        "tasks/cancel",
        json!({"id": "no-such-task"}),
        json!(55),
    );
    run.rpc(
        "pushNotificationConfig/set without task id",
        "tasks/pushNotificationConfig/set",
        json!({"pushNotificationConfig": {"url": push_url}}),
        json!(56),
    );
    run.rpc(
        "pushNotificationConfig/set unknown task",
        "tasks/pushNotificationConfig/set",
        json!({"taskId": "no-such-task", "pushNotificationConfig": {"url": push_url}}),
        json!(57),
    );
    run.rpc(
        "pushNotificationConfig/set non-http url",
        "tasks/pushNotificationConfig/set",
        json!({"taskId": task_id, "pushNotificationConfig": {"id": "cfg-x", "url": "ftp://example.invalid/hook"}}),
        json!(58),
    );
    run.rpc(
        "pushNotificationConfig/set url with userinfo",
        "tasks/pushNotificationConfig/set",
        json!({"taskId": task_id, "pushNotificationConfig": {"id": "cfg-x", "url": "http://user:pw@127.0.0.1:9/hook"}}),
        json!(59),
    );
    run.rpc(
        "pushNotificationConfig/set invalid config id",
        "tasks/pushNotificationConfig/set",
        json!({"taskId": task_id, "pushNotificationConfig": {"id": "bad id!", "url": push_url}}),
        json!(60),
    );
    run.rpc(
        "pushNotificationConfig/list without task id",
        "tasks/pushNotificationConfig/list",
        json!({}),
        json!(61),
    );
    run.rpc(
        "pushNotificationConfig/get without task id",
        "tasks/pushNotificationConfig/get",
        json!({}),
        json!(62),
    );

    let exchanges = std::mem::take(&mut run.exchanges);
    server.stop();

    // Fail closed when no pairing token is configured (the listener resolves it once
    // at start; route_request is what each connection runs).
    let request = a2a::parse_http_request(
        &format!("POST / HTTP/1.1\r\nAuthorization: Bearer {TEST_TOKEN}\r\nContent-Length: 2"),
        "{}",
    )
    .unwrap();
    let raw = a2a::route_request(&store, &request, "http://<addr>", None);
    let no_token = reply_json(&mut n, &parse_reply(&raw));

    check_or_record(
        AREA,
        "a2a.json",
        &json!({
            "driver": "Real A2aServer on 127.0.0.1 port 0, one connection per request; CA_HOME is a temp dir, file vault, test pairing token.",
            "pairing_token": TEST_TOKEN,
            "card_path": CARD_PATH,
            "notes": [
                "<addr> is the listener's 127.0.0.1:<port>; <pkg_version> is CARGO_PKG_VERSION.",
                "Content-Length is checked against the raw body (content_length_matches_body) instead of stored.",
                "Every reply carries Connection: close."
            ],
            "exchanges": exchanges,
            "no_server_token": {
                "request": {"method": "POST", "path": "/", "headers": [["Authorization", format!("Bearer {TEST_TOKEN}")]], "body": {}},
                "response": no_token,
            },
        }),
    );
}
