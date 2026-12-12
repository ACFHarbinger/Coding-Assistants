//! A scripted fake of CA control for the TUI tests: a `TcpListener` on
//! 127.0.0.1:0 that answers canned JSON per method and path and records every
//! request. It holds no hub: tests script the answers (shaped as the Python
//! routes answer, mostly copied from `fixtures/golden/`) and assert on the
//! requests the TUI sent. Unknown paths get the router's own
//! `404 {"error": "not found"}`.

#![allow(dead_code)]

use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use tui::control::{Control, ControlConfig, HttpControl};

/// One request the TUI sent.
#[derive(Debug, Clone)]
pub struct Request {
    pub method: String,
    pub path: String,
    pub query: Vec<(String, String)>,
    pub headers: Vec<(String, String)>,
    pub body: Value,
}

impl Request {
    pub fn q(&self, key: &str) -> Option<&str> {
        self.query
            .iter()
            .find(|(k, _)| k == key)
            .map(|(_, v)| v.as_str())
    }

    pub fn header(&self, name: &str) -> Option<&str> {
        self.headers
            .iter()
            .find(|(k, _)| k.eq_ignore_ascii_case(name))
            .map(|(_, v)| v.as_str())
    }
}

type Handler = Arc<dyn Fn(&Request) -> (u16, Value) + Send + Sync>;

struct Route {
    method: String,
    path: String,
    handler: Handler,
}

pub struct FakeControl {
    port: u16,
    log: Arc<Mutex<Vec<Request>>>,
    routes: Arc<Mutex<Vec<Route>>>,
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl FakeControl {
    /// A fake with no routes: every path is the router's 404.
    pub fn start() -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind 127.0.0.1:0");
        let port = listener.local_addr().unwrap().port();
        let log = Arc::new(Mutex::new(Vec::new()));
        let routes: Arc<Mutex<Vec<Route>>> = Arc::new(Mutex::new(Vec::new()));
        let stop = Arc::new(AtomicBool::new(false));
        let (log2, routes2, stop2) = (log.clone(), routes.clone(), stop.clone());
        let thread = std::thread::spawn(move || {
            for stream in listener.incoming() {
                if stop2.load(Ordering::SeqCst) {
                    break;
                }
                if let Ok(stream) = stream {
                    serve_one(stream, &log2, &routes2);
                }
            }
        });
        Self {
            port,
            log,
            routes,
            stop,
            thread: Some(thread),
        }
    }

    /// A fake that answers every read `HubReadModel::load` makes, as an empty
    /// hub with no `settings.toml` would. Backups stay unrouted, as on today's
    /// control.
    pub fn with_empty_hub() -> Self {
        let fake = Self::start();
        fake.on("GET", "/ca/settings/effective", effective_missing_file());
        fake.on(
            "GET",
            "/ca/settings/load-status",
            json!({"status": "missing"}),
        );
        fake.on("GET", "/ca/settings/profiles", json!([]));
        fake.on("GET", "/ca/settings/audit-events", json!([]));
        fake.on("GET", "/ca/settings/agent-budgets", json!([]));
        fake.on("GET", "/ca/agents/data-dir", json!("/fake/data"));
        for path in [
            "/ca/sessions",
            "/ca/agents",
            "/ca/team",
            "/ca/channels/messages",
            "/ca/messages",
            "/ca/tasks",
            "/ca/roles/gate-approvals",
            "/ca/wakes",
            "/ca/audit",
            "/ca/metrics",
        ] {
            fake.on("GET", path, json!([]));
        }
        fake
    }

    pub fn url(&self) -> String {
        format!("http://127.0.0.1:{}", self.port)
    }

    pub fn control(&self) -> Arc<dyn Control> {
        Arc::new(HttpControl::new(ControlConfig::new(self.url(), None)))
    }

    /// Answer `method path` with 200 and `value` (later registrations win).
    pub fn on(&self, method: &str, path: &str, value: Value) {
        self.on_fn(method, path, move |_| (200, value.clone()));
    }

    pub fn on_status(&self, method: &str, path: &str, status: u16, value: Value) {
        self.on_fn(method, path, move |_| (status, value.clone()));
    }

    pub fn on_fn(
        &self,
        method: &str,
        path: &str,
        handler: impl Fn(&Request) -> (u16, Value) + Send + Sync + 'static,
    ) {
        self.routes.lock().unwrap().push(Route {
            method: method.to_string(),
            path: path.to_string(),
            handler: Arc::new(handler),
        });
    }

    pub fn requests(&self) -> Vec<Request> {
        self.log.lock().unwrap().clone()
    }

    /// Every request that is not a GET.
    pub fn writes(&self) -> Vec<Request> {
        self.requests()
            .into_iter()
            .filter(|r| r.method != "GET")
            .collect()
    }

    pub fn last(&self, method: &str, path: &str) -> Option<Request> {
        self.requests()
            .into_iter()
            .rev()
            .find(|r| r.method == method && r.path == path)
    }

    pub fn clear_log(&self) {
        self.log.lock().unwrap().clear();
    }
}

impl Drop for FakeControl {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::SeqCst);
        let _ = TcpStream::connect(("127.0.0.1", self.port));
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

fn serve_one(stream: TcpStream, log: &Mutex<Vec<Request>>, routes: &Mutex<Vec<Route>>) {
    let mut reader = BufReader::new(stream.try_clone().unwrap());
    let mut line = String::new();
    if reader.read_line(&mut line).unwrap_or(0) == 0 {
        return;
    }
    let mut parts = line.split_whitespace();
    let method = parts.next().unwrap_or_default().to_string();
    let target = parts.next().unwrap_or_default().to_string();
    let mut headers = Vec::new();
    loop {
        let mut h = String::new();
        if reader.read_line(&mut h).unwrap_or(0) == 0 || h == "\r\n" {
            break;
        }
        if let Some((k, v)) = h.trim_end().split_once(':') {
            headers.push((k.trim().to_string(), v.trim().to_string()));
        }
    }
    let length = headers
        .iter()
        .find(|(k, _)| k.eq_ignore_ascii_case("content-length"))
        .and_then(|(_, v)| v.parse::<usize>().ok())
        .unwrap_or(0);
    let mut raw = vec![0; length];
    let _ = reader.read_exact(&mut raw);
    let body = if raw.is_empty() {
        Value::Null
    } else {
        serde_json::from_slice(&raw).unwrap_or(Value::String(String::from_utf8_lossy(&raw).into()))
    };
    let (path, query) = match target.split_once('?') {
        Some((p, q)) => (p.to_string(), parse_query(q)),
        None => (target.clone(), vec![]),
    };
    let request = Request {
        method,
        path,
        query,
        headers,
        body,
    };
    log.lock().unwrap().push(request.clone());
    let handler = routes
        .lock()
        .unwrap()
        .iter()
        .rev()
        .find(|r| r.method == request.method && r.path == request.path)
        .map(|r| r.handler.clone());
    let (status, value) = match handler {
        Some(h) => h(&request),
        None => (404, json!({"error": "not found"})),
    };
    let data = serde_json::to_vec(&value).unwrap();
    let mut stream = stream;
    let _ = write!(
        stream,
        "HTTP/1.0 {status} X\r\nContent-Type: application/json; charset=utf-8\r\nContent-Length: {}\r\n\r\n",
        data.len()
    );
    let _ = stream.write_all(&data);
}

fn parse_query(q: &str) -> Vec<(String, String)> {
    q.split('&')
        .filter(|p| !p.is_empty())
        .map(|p| {
            let (k, v) = p.split_once('=').unwrap_or((p, ""));
            (decode(k), decode(v))
        })
        .collect()
}

fn decode(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out = Vec::new();
    let mut i = 0;
    while i < bytes.len() {
        match bytes[i] {
            b'%' if i + 2 < bytes.len() => {
                let hex = std::str::from_utf8(&bytes[i + 1..i + 3]).unwrap();
                out.push(u8::from_str_radix(hex, 16).unwrap());
                i += 3;
            }
            b'+' => {
                out.push(b' ');
                i += 1;
            }
            b => {
                out.push(b);
                i += 1;
            }
        }
    }
    String::from_utf8(out).unwrap()
}

// ---------------------------------------------------------------------------- golden fixtures

pub fn golden_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../fixtures/golden")
}

/// The cases of a golden file: a bare list, or `{"cases": [...]}`.
pub fn golden_cases(rel: &str) -> Vec<Value> {
    let text = std::fs::read_to_string(golden_root().join(rel))
        .unwrap_or_else(|e| panic!("read fixture {rel}: {e}"));
    let value: Value = serde_json::from_str(&text).unwrap();
    match value {
        Value::Array(cases) => cases,
        Value::Object(mut map) => match map.remove("cases") {
            Some(Value::Array(cases)) => cases,
            _ => panic!("{rel}: no cases"),
        },
        _ => panic!("{rel}: not a case list"),
    }
}

/// Case `index`'s `output`, with its placeholders filled.
pub fn golden_output(rel: &str, index: usize) -> Value {
    let case = golden_cases(rel).remove(index);
    fill(case.get("output").cloned().unwrap_or(Value::Null))
}

/// `missingFile` from `keyring_settings/effective.json`: the answer of
/// `GET /ca/settings/effective` with no `settings.toml`.
pub fn effective_missing_file() -> Value {
    golden_named("keyring_settings/effective.json", "missingFile")
}

pub fn golden_named(rel: &str, key: &str) -> Value {
    let text = std::fs::read_to_string(golden_root().join(rel)).unwrap();
    let value: Value = serde_json::from_str(&text).unwrap();
    fill(value[key].clone())
}

/// Replace recorder placeholders (`<uuid:3>`, `<ts:7>`, `<event_hash:0>`,
/// `<observed_at>`, `<data_dir>`) with stable stand-ins, inside any string.
pub fn fill(value: Value) -> Value {
    match value {
        Value::String(s) => Value::String(fill_text(&s)),
        Value::Array(items) => Value::Array(items.into_iter().map(fill).collect()),
        Value::Object(map) => Value::Object(map.into_iter().map(|(k, v)| (k, fill(v))).collect()),
        other => other,
    }
}

fn fill_text(s: &str) -> String {
    let mut out = String::new();
    let mut rest = s;
    while let Some(start) = rest.find('<') {
        out.push_str(&rest[..start]);
        let after = &rest[start + 1..];
        let Some(end) = after.find('>') else {
            out.push_str(&rest[start..]);
            return out;
        };
        let token = &after[..end];
        let (name, n) = match token.split_once(':') {
            Some((name, n)) => (name, n.parse::<u64>().ok()),
            None => (token, Some(0)),
        };
        let known = name.chars().all(|c| c.is_ascii_lowercase() || c == '_') && n.is_some();
        if !known {
            out.push('<');
            rest = after;
            continue;
        }
        let n = n.unwrap();
        out.push_str(&match name {
            "uuid" => format!("00000000-0000-4000-8000-{n:012}"),
            "ts" => format!("2026-12-11T00:{:02}:{:02}.000Z", n / 60, n % 60),
            "event_hash" => format!("{:064x}", n + 1),
            "observed_at" => "2026-12-11T00:00:00.000Z".to_string(),
            "data_dir" => "/fake/data".to_string(),
            other => format!("{other}-{n}"),
        });
        rest = &after[end + 1..];
    }
    out.push_str(rest);
    out
}

/// An agent row as `GET /ca/agents` answers it.
pub fn agent(id: &str, display_name: &str, team_member: bool) -> Value {
    json!({
        "animated_avatar": false, "avatar_attachment_id": null, "card_json": null,
        "created_at": "2026-12-11T00:00:00.000Z", "custom_display_name": false,
        "display_name": display_name, "effective_oversight_role": null, "id": id,
        "oversight_role": null, "role": null, "team_member": team_member,
        "vtuber_character": null,
    })
}

/// A message row as the message routes answer it.
pub fn message(id: &str, from: &str, to: &str, body: &str, status: &str) -> Value {
    json!({
        "acked_at": null, "body": body, "created_at": "2026-12-11T00:00:01.000Z",
        "from_agent": from, "id": id, "kind": "message", "status": status,
        "subject": null, "task_id": null, "to_agent": to, "workspace_path": null,
    })
}

/// A test PATH directory holding fake harness executables that just `cat`.
pub fn fake_exe_dir(dir: &std::path::Path, names: &[&str]) -> std::ffi::OsString {
    use std::os::unix::fs::PermissionsExt;
    for name in names {
        let path = dir.join(name);
        std::fs::write(&path, "#!/bin/sh\nexec cat\n").unwrap();
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o755)).unwrap();
    }
    dir.as_os_str().to_os_string()
}

/// Load the read model from `fake` and build the app the way `run` does.
pub fn new_app(fake: &FakeControl, home: PathBuf) -> tui::app::AppState {
    let control = fake.control();
    let effective = control.effective_settings(None).unwrap();
    let read_model = tui::HubReadModel::load(control.as_ref(), None, None).unwrap();
    tui::app::AppState::new(
        &tui::TuiOptions::default(),
        control,
        home,
        &effective,
        read_model,
    )
}
