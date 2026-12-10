//! Golden recorder, lane P1 unit `store_memory` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/store_memory/.
//!
//! One fixture per Tauri command: the 19 memory commands
//! (`src-tauri/src/commands/messager/memory.rs`), the 36 messaging commands
//! (`src-tauri/src/commands/messager/messaging.rs`) and `hub_tagged_send_counts`
//! (`goal_counts.rs`). Each file is a list of cases:
//!
//! * `setup` (optional): steps applied before the call, in order. `{"op": "command",
//!   "command", "input"}` replays another command with the same dispatcher; the other
//!   ops name the store or settings call they make.
//! * `input`: the invoke payload as the desktop sends it (top-level parameters in
//!   camelCase, `args` structs in their serde shape).
//! * `output`: the command's JSON result, or `{"error": text}` for an `Err(String)`.
//! * `effects` (optional): store state read back after the call.
//! * `embedder: "test-hash"` marks semantic and hybrid cases, which run on the
//!   `cfg(test)` hash embedder; the vectors unit covers the real model.
//!
//! Every fixture starts from the same seeded hub (`_seed.json`). Values are normalized
//! in this order: the seed manifest, then for each case `setup`, `input`, `output`,
//! `effects`. UUIDs and timestamps (also those embedded in longer strings) become
//! `<uuid:N>` / `<ts:N>`, the temp data dir becomes `<hub>`, audit hashes become
//! `<hash:N>` and 8-character memory-id prefixes become `<prefix8:<uuid:N>>`.

use crate::golden::{check_or_record, Normalizer};
use crate::store::{
    HubStore, MemoryScope, MemoryTier, MessageKind, MessageStatus, WakePolicy, WakeStatus,
};
use crate::{LinkSuggestionMode, SettingsStore};
use serde::Serialize;
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, HashMap};
use std::path::PathBuf;

const AREA: &str = "store_memory";

fn val<T: Serialize>(value: T) -> Value {
    serde_json::to_value(value).expect("store records serialize")
}

fn opt_s(input: &Value, key: &str) -> Option<String> {
    input.get(key).and_then(Value::as_str).map(str::to_string)
}

fn req_s(input: &Value, key: &str) -> String {
    opt_s(input, key).unwrap_or_else(|| panic!("fixture input is missing `{key}`: {input}"))
}

fn opt_b(input: &Value, key: &str) -> Option<bool> {
    input.get(key).and_then(Value::as_bool)
}

fn opt_u(input: &Value, key: &str) -> Option<u64> {
    input.get(key).and_then(Value::as_u64)
}

fn opt_list(input: &Value, key: &str) -> Option<Vec<String>> {
    input.get(key).and_then(Value::as_array).map(|items| {
        items
            .iter()
            .map(|item| item.as_str().expect("string list").to_string())
            .collect()
    })
}

fn tier(raw: Option<String>) -> Result<Option<MemoryTier>, String> {
    raw.as_deref()
        .map(MemoryTier::parse)
        .transpose()
        .map_err(|e| e.to_string())
}

fn scope(raw: Option<String>) -> Result<Option<MemoryScope>, String> {
    raw.as_deref()
        .map(MemoryScope::parse)
        .transpose()
        .map_err(|e| e.to_string())
}

/// `(record, score)` hits in the shape of the Tauri `ScoredMemoryRecord`
/// (record fields flattened, plus `score`).
fn scored(hits: Vec<(crate::store::MemoryRecord, f32)>) -> Vec<Value> {
    hits.into_iter()
        .map(|(record, score)| {
            let mut value = val(record);
            value["score"] = json!(score);
            value
        })
        .collect()
}

/// End index of an RFC 3339 timestamp starting at `i`, if there is one.
fn ts_end(b: &[u8], i: usize) -> Option<usize> {
    const PATTERN: &[u8] = b"dddd-dd-ddTdd:dd:dd";
    if i + PATTERN.len() > b.len() {
        return None;
    }
    for (k, p) in PATTERN.iter().enumerate() {
        let c = b[i + k];
        let ok = if *p == b'd' {
            c.is_ascii_digit()
        } else {
            c == *p
        };
        if !ok {
            return None;
        }
    }
    let mut j = i + PATTERN.len();
    if j < b.len() && b[j] == b'.' {
        j += 1;
        while j < b.len() && b[j].is_ascii_digit() {
            j += 1;
        }
    }
    if j < b.len() && b[j] == b'Z' {
        return Some(j + 1);
    }
    let offset = j + 6 <= b.len()
        && (b[j] == b'+' || b[j] == b'-')
        && b[j + 1].is_ascii_digit()
        && b[j + 2].is_ascii_digit()
        && b[j + 3] == b':'
        && b[j + 4].is_ascii_digit()
        && b[j + 5].is_ascii_digit();
    offset.then_some(j + 6)
}

struct Rec {
    command: &'static str,
    _dir: tempfile::TempDir,
    root: PathBuf,
    store: HubStore,
    syms: BTreeMap<String, String>,
    norm: Normalizer,
    hashes: HashMap<String, String>,
    prefixes: Vec<(String, String)>,
    pending_setup: Vec<Value>,
    cases: Vec<Value>,
    seed: Value,
}

impl Rec {
    /// A fresh hub in a system temp dir (outside any Git work tree, which
    /// `hub_export_markdown_git` depends on), seeded the same way every time.
    fn new(command: &'static str) -> Self {
        let dir = tempfile::tempdir().expect("tempdir");
        let root = dir.path().to_path_buf();
        let store = HubStore::open(&root).expect("open fixture hub");
        let mut norm = Normalizer::new();
        norm.add_path(root.display().to_string(), "<hub>");
        if let Ok(canonical) = root.canonicalize() {
            if canonical != root {
                norm.add_path(canonical.display().to_string(), "<hub>");
            }
        }
        let mut rec = Self {
            command,
            _dir: dir,
            root,
            store,
            syms: BTreeMap::new(),
            norm,
            hashes: HashMap::new(),
            prefixes: Vec::new(),
            pending_setup: Vec::new(),
            cases: Vec::new(),
            seed: Value::Null,
        };
        let manifest = rec.seed();
        rec.seed = rec.clean(manifest);
        rec
    }

    fn sym(&self, name: &str) -> String {
        self.syms
            .get(name)
            .unwrap_or_else(|| panic!("unknown fixture symbol {name}"))
            .clone()
    }

    fn bind(&mut self, name: &str, result: &Value) {
        match result {
            Value::String(s) => {
                self.syms.insert(name.into(), s.clone());
            }
            Value::Array(items) => {
                for (i, item) in items.iter().enumerate() {
                    self.bind(&format!("{name}.{i}"), item);
                }
            }
            Value::Object(map) => {
                let id = map["id"].as_str().expect("bound record has an id");
                self.syms.insert(name.into(), id.to_string());
            }
            other => panic!("cannot bind {other}"),
        }
    }

    /// Deterministic seed: team, six memories (one stale), two links, a direct
    /// message with a memory reference, a team broadcast, an agent post, a
    /// handoff, a custom channel, a saved workspace and a work session.
    fn seed(&mut self) -> Value {
        let s = &self.store;
        for agent in ["claude", "grok", "gemini"] {
            s.set_team_member(agent, true).unwrap();
        }
        let ws_dir = self.root.join("ws-alpha");
        std::fs::create_dir_all(&ws_dir).unwrap();
        let workspace = s
            .save_workspace(None, "Alpha", &ws_dir.display().to_string(), None)
            .unwrap();
        let memories: [(&str, MemoryTier, MemoryScope, Option<&str>, Option<&str>, Option<&str>, &str, &[&str]); 6] = [
            ("alpha", MemoryTier::ShortTerm, MemoryScope::Global, Some("claude"), None,
             Some("Checkout retry policy"),
             "Retry the checkout payment call three times with exponential backoff before failing.",
             &["checkout", "payments"]),
            ("beta", MemoryTier::ShortTerm, MemoryScope::Global, Some("grok"), None,
             Some("Checkout retry follow-up"),
             "Checkout payment retries need backoff and an idempotency key.",
             &["checkout", "retries"]),
            ("gamma", MemoryTier::Episodic, MemoryScope::Workspace, Some("gemini"), Some("/work/alpha"),
             Some("Release notes cadence"),
             "Release notes are drafted from merged pull requests every Friday.",
             &["release"]),
            ("delta", MemoryTier::Semantic, MemoryScope::Global, None, None, None,
             "The hub database lives in the data directory as hub.db.",
             &["hub"]),
            ("eps", MemoryTier::ShortTerm, MemoryScope::Workspace, Some("claude"), Some("/work/beta"),
             Some("Flaky sync test"),
             "The sync merge test is flaky under parallel load.",
             &["tests"]),
            ("zeta", MemoryTier::ShortTerm, MemoryScope::Global, Some("grok"), None,
             Some("Old scratch note"),
             "Scratch note superseded by the release plan.",
             &["scratch"]),
        ];
        let mut ids = Vec::new();
        for (name, tier, scope, agent, ws, title, body, tags) in memories {
            let tags: Vec<String> = tags.iter().map(|t| t.to_string()).collect();
            let record = s
                .write_memory(tier, scope, agent, ws, title, body, &tags)
                .unwrap();
            ids.push(record.id.clone());
            self.syms.insert(format!("m.{name}"), record.id);
        }
        let s = &self.store;
        s.mark_memory_stale(&ids[5], true).unwrap();
        let link1 = s
            .link_memories(&ids[2], &ids[3], Some("supports"), "gemini")
            .unwrap();
        let link2 = s.link_memories(&ids[3], &ids[4], None, "human").unwrap();
        let dm = s
            .send_message(
                "human",
                "claude",
                MessageKind::Message,
                &format!("Please review [Memory #{}] before standup.", ids[0]),
                Some("channel:general"),
                None,
                None,
            )
            .unwrap();
        let team = s
            .send_message_to_team(
                "human",
                MessageKind::Message,
                "Standup moved to 10:00.",
                Some("channel:general:standup"),
                None,
                None,
            )
            .unwrap();
        let post = s
            .send_message(
                "grok",
                "human",
                MessageKind::Message,
                "Build is green on main.",
                Some("channel:general"),
                None,
                None,
            )
            .unwrap();
        let handoff = s
            .send_message(
                "grok",
                "claude",
                MessageKind::Handoff,
                "Handing off the checkout retry work.",
                None,
                Some("/work/alpha"),
                Some("task-7"),
            )
            .unwrap();
        let channel = s
            .create_channel("Design Review", Some("UI reviews"))
            .unwrap();
        let members = vec!["claude".to_string(), "grok".to_string()];
        let session = s
            .create_work_session_with_members_in_workspace("Release sync", Some(&members), None)
            .unwrap();
        let memory_records: Vec<Value> = ids
            .iter()
            .map(|id| val(s.get_memory(id).unwrap().unwrap()))
            .collect();
        let manifest = json!({
            "team_members": ["claude", "grok", "gemini"],
            "workspace": val(&workspace),
            "memories": memory_records,
            "memory_symbols": ["alpha", "beta", "gamma", "delta", "eps", "zeta (marked stale)"],
            "links": [val(&link1), val(&link2)],
            "messages": {
                "dm": val(&dm),
                "team": val(&team),
                "post": val(&post),
                "handoff": val(&handoff),
            },
            "channel": val(&channel),
            "work_session": val(&session),
        });
        self.syms.insert("ws.alpha".into(), workspace.id.clone());
        self.syms.insert("link.gd".into(), link1.id.clone());
        self.syms.insert("link.de".into(), link2.id.clone());
        self.syms.insert("msg.dm".into(), dm.id.clone());
        for (i, m) in team.iter().enumerate() {
            self.syms.insert(format!("msg.team.{i}"), m.id.clone());
        }
        self.syms.insert("msg.post".into(), post.id.clone());
        self.syms.insert("msg.handoff".into(), handoff.id.clone());
        self.syms.insert("session".into(), session.id.clone());
        manifest
    }

    // ── symbol resolution and normalization ────────────────────────────────

    fn resolve(&mut self, value: &Value) -> Value {
        match value {
            Value::String(s) => {
                if let Some(name) = s.strip_prefix('$').filter(|n| !n.starts_with('{')) {
                    return Value::String(self.sym(name));
                }
                let mut out = String::new();
                let mut rest = s.as_str();
                while let Some(start) = rest.find("${") {
                    out.push_str(&rest[..start]);
                    let end = rest[start..].find('}').expect("closing brace") + start;
                    let name = &rest[start + 2..end];
                    out.push_str(&self.interpolate(name));
                    rest = &rest[end + 1..];
                }
                out.push_str(rest);
                Value::String(out)
            }
            Value::Array(items) => Value::Array(items.iter().map(|v| self.resolve(v)).collect()),
            Value::Object(map) => Value::Object(
                map.iter()
                    .map(|(k, v)| (k.clone(), self.resolve(v)))
                    .collect(),
            ),
            other => other.clone(),
        }
    }

    fn interpolate(&mut self, name: &str) -> String {
        if let Some(target) = name.strip_prefix("p8:") {
            let id = self.sym(target);
            let prefix = id[..8].to_string();
            let label = self.norm.normalize_str(&id);
            if !self.prefixes.iter().any(|(p, _)| *p == prefix) {
                self.prefixes
                    .push((prefix.clone(), format!("<prefix8:{label}>")));
            }
            return prefix;
        }
        self.sym(name)
    }

    fn clean(&mut self, value: Value) -> Value {
        let value = self.prep(value);
        let value = self.norm.normalize(value);
        self.post(value)
    }

    fn prep(&mut self, value: Value) -> Value {
        match value {
            Value::String(s) => Value::String(self.mask_embedded_ts(&s)),
            Value::Array(items) => Value::Array(items.into_iter().map(|v| self.prep(v)).collect()),
            Value::Object(map) => {
                let mut out = Map::new();
                for (k, v) in map {
                    let v = match v {
                        Value::String(hash) if k.ends_with("_hash") => {
                            let next = self.hashes.len() + 1;
                            Value::String(
                                self.hashes
                                    .entry(hash)
                                    .or_insert_with(|| format!("<hash:{next}>"))
                                    .clone(),
                            )
                        }
                        other => self.prep(other),
                    };
                    out.insert(k, v);
                }
                Value::Object(out)
            }
            other => other,
        }
    }

    fn mask_embedded_ts(&mut self, s: &str) -> String {
        let b = s.as_bytes();
        let mut out = String::with_capacity(s.len());
        let (mut i, mut last) = (0, 0);
        while i < b.len() {
            if let Some(end) = ts_end(b, i) {
                let sub = &s[i..end];
                if chrono::DateTime::parse_from_rfc3339(sub).is_ok() {
                    out.push_str(&s[last..i]);
                    out.push_str(&self.norm.normalize_str(sub));
                    i = end;
                    last = end;
                    continue;
                }
            }
            i += 1;
        }
        out.push_str(&s[last..]);
        out
    }

    fn post(&self, value: Value) -> Value {
        match value {
            Value::String(mut s) => {
                for (prefix, label) in &self.prefixes {
                    s = s.replace(prefix.as_str(), label);
                }
                Value::String(s)
            }
            Value::Array(items) => Value::Array(items.into_iter().map(|v| self.post(v)).collect()),
            Value::Object(map) => {
                Value::Object(map.into_iter().map(|(k, v)| (k, self.post(v))).collect())
            }
            other => other,
        }
    }

    // ── cases ──────────────────────────────────────────────────────────────

    fn setup(&mut self, op: Value) {
        let resolved = self.resolve(&op);
        let s = &self.store;
        let result = match resolved["op"].as_str().expect("setup op") {
            "command" => {
                let command = resolved["command"].as_str().unwrap();
                self.call(command, &resolved["input"])
                    .unwrap_or_else(|e| panic!("setup {op} failed: {e}"))
            }
            "store.upsert_role" => {
                let a = &resolved["args"];
                val(s
                    .upsert_role(
                        &req_s(a, "id"),
                        &req_s(a, "display_name"),
                        a["daily_ungated_quota"].as_i64(),
                        a["max_broadcast_recipients"].as_i64(),
                        false,
                        false,
                        false,
                        &[],
                    )
                    .unwrap())
            }
            "store.assign_agent_role" => {
                let a = &resolved["args"];
                s.assign_agent_role(&req_s(a, "agent_id"), &req_s(a, "role_id"))
                    .unwrap();
                Value::Null
            }
            "settings.set_orchestration" => {
                let a = &resolved["args"];
                let mut settings = SettingsStore::open(&self.root);
                let value = a["value"].as_bool().unwrap();
                match a["key"].as_str().unwrap() {
                    "export_enabled" => settings.set_export_enabled(value).unwrap(),
                    "auto_enrollment_allowed" => {
                        settings.set_auto_enrollment_allowed(value).unwrap()
                    }
                    other => panic!("unsupported settings key {other}"),
                }
                settings.save().unwrap();
                Value::Null
            }
            "sql.insert_memory_without_vector" => {
                // A row written before M1 vectors existed: no memory_vectors entry.
                let a = &resolved["args"];
                let conn = rusqlite::Connection::open(self.root.join("hub.db")).unwrap();
                conn.execute(
                    "INSERT INTO memories(id, scope, workspace_path, tier, agent_id, title, body, \
                     tags_json, created_at, updated_at, stale, source_event_id) \
                     VALUES (?1, 'global', NULL, ?2, NULL, ?3, ?4, '[]', ?5, ?5, 0, NULL)",
                    rusqlite::params![
                        req_s(a, "id"),
                        req_s(a, "tier"),
                        opt_s(a, "title"),
                        req_s(a, "body"),
                        req_s(a, "created_at"),
                    ],
                )
                .unwrap();
                Value::Null
            }
            "sql.set_meta" => {
                let a = &resolved["args"];
                let conn = rusqlite::Connection::open(self.root.join("hub.db")).unwrap();
                conn.execute(
                    "INSERT INTO meta(key, value) VALUES (?1, ?2) \
                     ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    rusqlite::params![req_s(a, "key"), req_s(a, "value")],
                )
                .unwrap();
                Value::Null
            }
            other => panic!("unknown setup op {other}"),
        };
        if let Some(name) = op.get("bind").and_then(Value::as_str) {
            self.bind(name, &result);
        }
        let mut recorded = resolved;
        recorded.as_object_mut().unwrap().remove("bind");
        self.pending_setup.push(recorded);
    }

    fn case(&mut self, input: Value) {
        let resolved = self.resolve(&input);
        let output = match self.call(self.command, &resolved) {
            Ok(value) => value,
            Err(error) => json!({ "error": error }),
        };
        let mut case = Map::new();
        let setup = std::mem::take(&mut self.pending_setup);
        if !setup.is_empty() {
            case.insert("setup".into(), self.clean(Value::Array(setup)));
        }
        case.insert("input".into(), self.clean(resolved));
        case.insert("output".into(), self.clean(output));
        self.cases.push(Value::Object(case));
    }

    fn last(&mut self) -> &mut Map<String, Value> {
        self.cases
            .last_mut()
            .and_then(Value::as_object_mut)
            .expect("a case was recorded")
    }

    fn effects(&mut self, value: Value) {
        let value = self.clean(value);
        self.last().insert("effects".into(), value);
    }

    fn note(&mut self, text: &str) {
        self.last().insert("note".into(), json!(text));
    }

    fn test_hash(&mut self) {
        self.last().insert("embedder".into(), json!("test-hash"));
    }

    fn finish(self) {
        assert!(
            !self.pending_setup.is_empty() || !self.cases.is_empty(),
            "no cases for {}",
            self.command
        );
        assert!(self.pending_setup.is_empty(), "setup without a case");
        check_or_record(
            AREA,
            &format!("{}.json", self.command),
            &Value::Array(self.cases),
        );
    }

    // ── effect readers ─────────────────────────────────────────────────────

    fn memory(&self, sym: &str) -> Value {
        val(self.store.get_memory(&self.sym(sym)).unwrap())
    }

    fn all_memories(&self) -> Value {
        val(self.store.list_memories(None, None, None, true).unwrap())
    }

    fn links_of(&self, sym: &str) -> Value {
        val(self.store.list_memory_links(&self.sym(sym)).unwrap())
    }

    fn messages_with_subject(&self, subject: &str) -> Value {
        val(self
            .store
            .list_messages(None, None)
            .unwrap()
            .into_iter()
            .filter(|m| m.subject.as_deref() == Some(subject))
            .collect::<Vec<_>>())
    }

    fn message(&self, sym: &str) -> Value {
        val(self.store.get_message(&self.sym(sym)).unwrap())
    }

    fn wake_file(&self, id: &str) -> Value {
        let path = self.root.join("wake").join(format!("{id}.json"));
        match std::fs::read_to_string(path) {
            Ok(text) => serde_json::from_str(&text).unwrap(),
            Err(_) => Value::Null,
        }
    }

    fn read_file(&self, path: &str) -> Value {
        json!(std::fs::read_to_string(path).unwrap())
    }

    // ── the Tauri command bodies, called on the fixture hub ─────────────────

    fn export_enabled(&self) -> bool {
        SettingsStore::open(&self.root)
            .effective(None)
            .orchestration
            .export_enabled
    }

    fn call(&self, command: &str, i: &Value) -> Result<Value, String> {
        let s = &self.store;
        let e = |error: crate::store::HubError| error.to_string();
        Ok(match command {
            // memory.rs
            "hub_consolidate_memories" => {
                // LLMClient::chat_completion is stubbed by `provider_reply`
                // (null = provider error); the store calls are the real ones.
                let reply = opt_s(i, "provider_reply");
                let clusters = s.consolidation_clusters().map_err(e)?;
                let mut report = crate::ConsolidationReport {
                    clusters: clusters.len(),
                    consolidated: 0,
                    skipped: 0,
                    notice: None,
                };
                for cluster in clusters {
                    let summary = match reply.as_deref() {
                        Some(summary) if !summary.trim().is_empty() => summary.to_string(),
                        _ => {
                            report.skipped += 1;
                            report.notice = Some("Memory consolidation skipped: no provider summary was available; source memories were unchanged.".into());
                            continue;
                        }
                    };
                    if s.apply_consolidation(&cluster, &summary).is_ok() {
                        report.consolidated += 1;
                    } else {
                        report.skipped += 1;
                    }
                }
                val(report)
            }
            "hub_write_memory" => {
                let a = &i["args"];
                let tier = MemoryTier::parse(&req_s(a, "tier")).map_err(e)?;
                let scope = MemoryScope::parse(&req_s(a, "scope")).map_err(e)?;
                let tags = opt_list(a, "tags").unwrap_or_default();
                val(s
                    .write_memory(
                        tier,
                        scope,
                        opt_s(a, "agent").as_deref(),
                        opt_s(a, "workspace").as_deref(),
                        opt_s(a, "title").as_deref(),
                        &req_s(a, "body"),
                        &tags,
                    )
                    .map_err(e)?)
            }
            "hub_update_memory" => {
                let a = &i["args"];
                let tags = opt_list(a, "tags");
                val(s
                    .update_memory(
                        &req_s(a, "id"),
                        opt_s(a, "title").as_deref(),
                        &req_s(a, "body"),
                        tags.as_deref(),
                    )
                    .map_err(e)?)
            }
            "hub_list_memories" => {
                let scope = scope(opt_s(i, "scope"))?;
                let tier = tier(opt_s(i, "tier"))?;
                val(s
                    .list_memories(
                        scope,
                        tier,
                        opt_s(i, "workspace").as_deref(),
                        opt_b(i, "includeStale").unwrap_or(false),
                    )
                    .map_err(e)?)
            }
            "hub_search_memories" => val(s.search_memories(&req_s(i, "query")).map_err(e)?),
            "hub_mark_memory_stale" => {
                s.mark_memory_stale(&req_s(i, "id"), opt_b(i, "stale").unwrap())
                    .map_err(e)?;
                Value::Null
            }
            "hub_delete_memory" => {
                s.delete_memory(&req_s(i, "id")).map_err(e)?;
                Value::Null
            }
            "hub_promote_memory" => {
                let to = MemoryTier::parse(&req_s(i, "toTier")).map_err(e)?;
                val(s.promote_memory(&req_s(i, "id"), to).map_err(e)?)
            }
            "hub_compact_short_term" => val(s
                .compact_short_term(opt_u(i, "keepNewest").unwrap_or(50) as usize)
                .map_err(e)?),
            "hub_link_memories" => {
                let a = &i["args"];
                val(s
                    .link_memories(
                        &req_s(a, "from_memory_id"),
                        &req_s(a, "to_memory_id"),
                        opt_s(a, "relation").as_deref(),
                        &req_s(a, "created_by"),
                    )
                    .map_err(e)?)
            }
            "hub_unlink_memories" => {
                s.unlink_memories(&req_s(i, "linkId")).map_err(e)?;
                Value::Null
            }
            "hub_list_memory_links" => {
                val(s.list_memory_links(&req_s(i, "memoryId")).map_err(e)?)
            }
            "hub_related_memories" => val(s
                .related_memories(&req_s(i, "memoryId"), opt_u(i, "depth").unwrap_or(1) as u8)
                .map_err(e)?),
            "hub_memories_for_topic" => val(s.memories_for_topic(&req_s(i, "query")).map_err(e)?),
            "hub_suggest_links_for_memory" => val(s
                .suggest_links_for_memory(
                    &req_s(i, "memoryId"),
                    opt_u(i, "limit").unwrap_or(10) as usize,
                )
                .map_err(e)?),
            "hub_apply_link_suggestions" => {
                let mode = req_s(i, "mode");
                let parsed = LinkSuggestionMode::parse(&mode)
                    .ok_or_else(|| format!("unknown link_suggestion_mode: {mode}"))?;
                val(s
                    .apply_link_suggestions(
                        &req_s(i, "memoryId"),
                        parsed,
                        opt_u(i, "limit").unwrap_or(10) as usize,
                    )
                    .map_err(e)?)
            }
            "hub_search_memories_semantic" | "hub_search_memories_hybrid" => {
                let scope = scope(opt_s(i, "scope"))?;
                let tier = tier(opt_s(i, "tier"))?;
                let limit = opt_u(i, "limit").unwrap_or(20) as usize;
                let query = req_s(i, "query");
                let workspace = opt_s(i, "workspace");
                let hits = if command == "hub_search_memories_semantic" {
                    s.search_memories_semantic(&query, limit, scope, tier, workspace.as_deref())
                } else {
                    s.search_memories_hybrid(&query, limit, scope, tier, workspace.as_deref())
                }
                .map_err(e)?;
                let mut hits = scored(hits);
                if command == "hub_search_memories_hybrid" {
                    // RRF ties come out of a HashMap in arbitrary order; the
                    // fixture orders equal scores by body.
                    hits.sort_by(|a, b| {
                        let (sa, sb) = (a["score"].as_f64(), b["score"].as_f64());
                        sb.partial_cmp(&sa)
                            .unwrap()
                            .then_with(|| a["body"].as_str().cmp(&b["body"].as_str()))
                    });
                }
                Value::Array(hits)
            }
            "hub_reindex_memory_vectors" => json!(s.reindex_memory_vectors().map_err(e)?),

            // messaging.rs
            "hub_send_message" => {
                let a = &i["args"];
                let kind = MessageKind::parse(opt_s(a, "kind").as_deref().unwrap_or("message"))
                    .map_err(e)?;
                if kind.requires_tagged_send() {
                    return Err("wake messages must use hub_send_tagged_message so enrollment and policy are recorded".into());
                }
                let (from, to, body) = (req_s(a, "from"), req_s(a, "to"), req_s(a, "body"));
                let (subject, workspace, task) =
                    (opt_s(a, "subject"), opt_s(a, "workspace"), opt_s(a, "task"));
                if to == "team" {
                    let first = s
                        .send_message_to_team(
                            &from,
                            kind,
                            &body,
                            subject.as_deref(),
                            workspace.as_deref(),
                            task.as_deref(),
                        )
                        .map_err(e)?
                        .into_iter()
                        .next()
                        .ok_or_else(|| "team message produced no recipient records".to_string())?;
                    return Ok(val(first));
                }
                val(s
                    .send_message(
                        &from,
                        &to,
                        kind,
                        &body,
                        subject.as_deref(),
                        workspace.as_deref(),
                        task.as_deref(),
                    )
                    .map_err(e)?)
            }
            "hub_send_tagged_message" => {
                let a = &i["args"];
                val(s
                    .send_tagged_message_gated(
                        &req_s(a, "from"),
                        &opt_list(a, "to").unwrap(),
                        opt_b(a, "isTask").unwrap(),
                        opt_b(a, "isWake").unwrap(),
                        &req_s(a, "body"),
                        opt_s(a, "subject").as_deref(),
                        opt_s(a, "workspace").as_deref(),
                        opt_s(a, "task").as_deref(),
                        opt_s(a, "sessionId").as_deref(),
                    )
                    .map_err(e)?)
            }
            "hub_send_session_message" => {
                let a = &i["args"];
                val(s
                    .send_session_message(
                        &req_s(a, "from"),
                        &req_s(a, "sessionId"),
                        &opt_list(a, "to").unwrap(),
                        &req_s(a, "body"),
                        opt_s(a, "subject").as_deref(),
                        opt_s(a, "workspace").as_deref(),
                        opt_s(a, "task").as_deref(),
                    )
                    .map_err(e)?)
            }
            "hub_list_tagged_send_outcomes" => val(s
                .list_tagged_send_outcomes(&req_s(i, "subject"))
                .map_err(e)?),
            "hub_poll_messages" => val(s
                .poll_messages(&req_s(i, "to"), opt_b(i, "markAcked").unwrap_or(true))
                .map_err(e)?),
            "hub_list_messages" => {
                let status = opt_s(i, "status")
                    .as_deref()
                    .map(MessageStatus::parse)
                    .transpose()
                    .map_err(e)?;
                val(s
                    .list_messages(opt_s(i, "to").as_deref(), status)
                    .map_err(e)?)
            }
            "hub_mark_read" => val(s
                .mark_read(&req_s(i, "agent"), &req_s(i, "scope"), None)
                .map_err(e)?),
            "hub_list_read_markers" => val(s.list_read_markers(&req_s(i, "scope")).map_err(e)?),
            "hub_list_channels" => val(s.list_channels().map_err(e)?),
            "hub_create_channel" => val(s
                .create_channel(&req_s(i, "name"), opt_s(i, "topic").as_deref())
                .map_err(e)?),
            "hub_delete_channel" => {
                s.delete_channel(&req_s(i, "id")).map_err(e)?;
                Value::Null
            }
            "hub_list_channel_messages" => val(s
                .list_channel_messages(
                    &req_s(i, "channel"),
                    opt_u(i, "limit").unwrap_or(100) as usize,
                )
                .map_err(e)?),
            "hub_list_message_memories" => {
                val(s.list_message_memories(&req_s(i, "messageId")).map_err(e)?)
            }
            "hub_list_team_members" => val(s.list_team_members().map_err(e)?),
            "hub_set_team_member" => val(s
                .set_team_member(&req_s(i, "id"), opt_b(i, "enrolled").unwrap())
                .map_err(e)?),
            "hub_create_work_session" => {
                let members = opt_list(i, "memberIds");
                val(s
                    .create_work_session_with_members_in_workspace(
                        &req_s(i, "name"),
                        members.as_deref(),
                        opt_s(i, "workspaceId").as_deref(),
                    )
                    .map_err(e)?)
            }
            "hub_list_work_sessions" => val(s.list_work_sessions().map_err(e)?),
            "hub_add_work_session_member" => val(s
                .add_work_session_member(&req_s(i, "sessionId"), &req_s(i, "agentId"))
                .map_err(e)?),
            "hub_request_team_wakes" => val(s
                .request_team_wakes(
                    &req_s(i, "from"),
                    opt_s(i, "reason").as_deref(),
                    opt_s(i, "messageId").as_deref(),
                    opt_b(i, "humanGate").unwrap_or(false),
                )
                .map_err(e)?),
            "hub_request_wake" => val(s
                .request_wake(
                    &req_s(i, "target"),
                    opt_s(i, "reason").as_deref(),
                    opt_s(i, "messageId").as_deref(),
                    opt_b(i, "humanGate").unwrap_or(false),
                )
                .map_err(e)?),
            "hub_list_wakes" => val(s
                .list_wakes(
                    opt_s(i, "target").as_deref(),
                    opt_b(i, "pendingOnly").unwrap_or(false),
                )
                .map_err(e)?),
            "hub_export_markdown" => {
                if !self.export_enabled() {
                    return Err("export is disabled by orchestration policy".to_string());
                }
                json!(s.export_markdown(None).map_err(e)?.display().to_string())
            }
            "hub_export_markdown_git" => {
                if !self.export_enabled() {
                    return Err("export is disabled by orchestration policy".to_string());
                }
                val(s
                    .export_markdown_git(None, opt_s(i, "message").as_deref())
                    .map_err(e)?)
            }
            "hub_append_journal" => json!(s
                .append_private_journal(&req_s(i, "agent"), &req_s(i, "entry"))
                .map_err(e)?
                .display()
                .to_string()),
            "hub_data_dir" => json!(s.data_dir().display().to_string()),
            "hub_purge_stale_memories" => json!(s.purge_stale_memories().map_err(e)?),
            "hub_age_out_short_term" => json!(s
                .mark_short_term_stale_older_than(
                    i.get("hours").and_then(Value::as_i64).unwrap_or(72)
                )
                .map_err(e)?),
            "hub_set_message_status" => {
                let status = MessageStatus::parse(&req_s(i, "status")).map_err(e)?;
                val(s.set_message_status(&req_s(i, "id"), status).map_err(e)?)
            }
            "hub_update_message" | "hub_delete_message" => {
                let id = req_s(i, "id");
                let message = s
                    .get_message(&id)
                    .map_err(e)?
                    .ok_or_else(|| format!("message not found: {id}"))?;
                if message.from_agent != "human" {
                    return Err("only Harbinger may edit or delete a chat message".into());
                }
                if command == "hub_update_message" {
                    val(s.update_broadcast(&id, &req_s(i, "body")).map_err(e)?)
                } else {
                    json!(s.delete_broadcast(&id).map_err(e)?)
                }
            }
            "hub_resolve_wake" => {
                let status = match req_s(i, "status").as_str() {
                    "delivered" => WakeStatus::Delivered,
                    "cancelled" => WakeStatus::Cancelled,
                    "pending" => WakeStatus::Pending,
                    other => return Err(format!("unknown wake status: {other}")),
                };
                s.set_wake_status(&req_s(i, "id"), status).map_err(e)?;
                Value::Null
            }
            "hub_list_audit_events" => val(s
                .list_audit_events(opt_b(i, "pendingOnly").unwrap_or(false))
                .map_err(e)?),
            "hub_approve_audit" => {
                s.set_audit_status(&req_s(i, "id"), "approved").map_err(e)?;
                Value::Null
            }
            "hub_quarantine_audit" => {
                s.set_audit_status(&req_s(i, "id"), "quarantined")
                    .map_err(e)?;
                Value::Null
            }
            "hub_get_wake_policy" => val(s.get_wake_policy().map_err(e)?),
            "hub_set_wake_policy" => {
                let policy: WakePolicy =
                    serde_json::from_value(i["policy"].clone()).expect("policy shape");
                s.set_wake_policy(&policy).map_err(e)?;
                val(policy)
            }

            // goal_counts.rs
            "hub_tagged_send_counts" => val(s.tagged_send_counts().map_err(e)?),
            other => panic!("no dispatcher entry for {other}"),
        })
    }
}

fn cmd(command: &str, input: Value) -> Value {
    json!({ "op": "command", "command": command, "input": input })
}

fn cmd_bind(command: &str, input: Value, bind: &str) -> Value {
    json!({ "op": "command", "command": command, "input": input, "bind": bind })
}

fn tagged(from: &str, to: &[&str], is_task: bool, is_wake: bool, body: &str) -> Value {
    json!({ "args": {
        "from": from, "to": to, "isTask": is_task, "isWake": is_wake,
        "subject": null, "workspace": null, "task": null, "sessionId": null, "body": body,
    }})
}

fn search_input(query: &str, limit: Value, scope: Value, tier: Value, ws: Value) -> Value {
    json!({ "query": query, "limit": limit, "scope": scope, "tier": tier, "workspace": ws })
}

// ── memory commands ────────────────────────────────────────────────────────

fn rec_hub_consolidate_memories(r: &mut Rec) {
    let args = json!({ "model_config": { "provider": "stub" }, "workspace": null });
    r.case(json!({ "args": args, "provider_reply": null }));
    r.note("provider_reply stands in for LLMClient::chat_completion; null is a provider error");
    r.effects(json!({ "memories": r.all_memories() }));
    r.case(json!({ "args": args, "provider_reply": "   " }));
    r.note("a blank provider summary is skipped like an error");
    r.case(json!({
        "args": args,
        "provider_reply": "Checkout payments retry three times with backoff and an idempotency key."
    }));
    r.effects(json!({
        "memories": r.all_memories(),
        "links_alpha": r.links_of("m.alpha"),
    }));
    r.case(json!({ "args": args, "provider_reply": "unused" }));
    r.note("sources are stale after consolidation, so no cluster remains");
}

fn rec_hub_write_memory(r: &mut Rec) {
    let base = |tier: &str, scope: &str, ws: Value, body: &str, tags: Value| {
        json!({ "args": {
            "tier": tier, "scope": scope, "agent": "claude", "workspace": ws,
            "title": "Deploy window", "body": body, "tags": tags,
        }})
    };
    r.case(base(
        "short_term",
        "global",
        Value::Null,
        "Deploys happen after 16:00 UTC.",
        json!(["deploy", "ops"]),
    ));
    r.case(base(
        "semantic",
        "workspace",
        json!("/work/alpha"),
        "Alpha ships from the release branch.",
        Value::Null,
    ));
    r.case(base(
        "short",
        "global",
        Value::Null,
        "Alias tier name.",
        json!([]),
    ));
    r.note("`short` and `short-term` are accepted aliases of short_term");
    r.case(base("long_term", "global", Value::Null, "x", json!([])));
    r.case(base("episodic", "team", Value::Null, "x", json!([])));
    r.case(base("episodic", "workspace", Value::Null, "x", json!([])));
    r.case(base("episodic", "global", Value::Null, "   ", json!([])));
}

fn rec_hub_update_memory(r: &mut Rec) {
    r.case(json!({ "args": {
        "id": "$m.alpha", "title": "Checkout retry policy v2",
        "body": "Retry the checkout payment call five times.", "tags": ["checkout", "v2"],
    }}));
    r.case(json!({ "args": {
        "id": "$m.beta", "title": null, "body": "Retries need an idempotency key.", "tags": null,
    }}));
    r.note("tags null keeps the stored tags; title null clears the title");
    r.case(json!({ "args": { "id": "missing", "title": null, "body": "x", "tags": null }}));
    r.case(json!({ "args": { "id": "$m.alpha", "title": null, "body": " ", "tags": null }}));
}

fn rec_hub_list_memories(r: &mut Rec) {
    let q = |scope: Value, tier: Value, ws: Value, stale: Value| json!({ "scope": scope, "tier": tier, "workspace": ws, "includeStale": stale });
    r.case(q(Value::Null, Value::Null, Value::Null, Value::Null));
    r.case(q(Value::Null, Value::Null, Value::Null, json!(true)));
    r.case(q(json!("workspace"), Value::Null, Value::Null, Value::Null));
    r.case(q(
        Value::Null,
        json!("short_term"),
        Value::Null,
        Value::Null,
    ));
    r.case(q(
        Value::Null,
        Value::Null,
        json!("/work/alpha"),
        Value::Null,
    ));
    r.case(q(Value::Null, json!("long"), Value::Null, Value::Null));
    r.case(q(json!("team"), Value::Null, Value::Null, Value::Null));
}

fn rec_hub_search_memories(r: &mut Rec) {
    for query in [
        "checkout",
        "release",
        "hub.db",
        "superseded",
        "nothing-matches",
        "  ",
    ] {
        r.case(json!({ "query": query }));
    }
    r.note("empty query is rejected; stale rows (zeta: 'superseded') never match");
}

fn rec_hub_mark_memory_stale(r: &mut Rec) {
    r.case(json!({ "id": "$m.alpha", "stale": true }));
    let m = r.memory("m.alpha");
    r.effects(m);
    r.case(json!({ "id": "$m.alpha", "stale": false }));
    let m = r.memory("m.alpha");
    r.effects(m);
    r.case(json!({ "id": "missing", "stale": true }));
}

fn rec_hub_delete_memory(r: &mut Rec) {
    r.case(json!({ "id": "$m.delta" }));
    r.effects(json!({ "memory": r.memory("m.delta"), "links_gamma": r.links_of("m.gamma") }));
    r.note("memory_links rows cascade with the memory");
    r.case(json!({ "id": "$m.delta" }));
}

fn rec_hub_promote_memory(r: &mut Rec) {
    r.case(json!({ "id": "$m.alpha", "toTier": "episodic" }));
    let m = r.memory("m.alpha");
    r.effects(json!({ "source": m }));
    r.case(json!({ "id": "$m.gamma", "toTier": "episodic" }));
    r.note("same tier returns the source record unchanged");
    r.case(json!({ "id": "$m.gamma", "toTier": "short_term" }));
    r.case(json!({ "id": "$m.alpha", "toTier": "semantic" }));
    r.case(json!({ "id": "$m.beta", "toTier": "forever" }));
    r.case(json!({ "id": "missing", "toTier": "semantic" }));
}

fn rec_hub_compact_short_term(r: &mut Rec) {
    r.case(json!({ "keepNewest": null }));
    r.case(json!({ "keepNewest": 1 }));
    r.effects(json!({ "memories": r.all_memories() }));
    r.case(json!({ "keepNewest": 0 }));
}

fn rec_hub_link_memories(r: &mut Rec) {
    let link = |from: &str, to: &str, relation: Value, by: &str| {
        json!({ "args": {
            "from_memory_id": from, "to_memory_id": to, "relation": relation, "created_by": by,
        }})
    };
    r.case(link("$m.alpha", "$m.beta", json!("extends"), "claude"));
    r.case(link("$m.alpha", "$m.beta", Value::Null, "grok"));
    r.note("duplicate edges between the same pair are allowed");
    r.case(link("$m.alpha", "$m.alpha", Value::Null, "claude"));
    r.case(link("missing", "$m.beta", Value::Null, "claude"));
    r.case(link("$m.alpha", "missing", Value::Null, "claude"));
    r.case(link("$m.alpha", "$m.beta", Value::Null, "  "));
}

fn rec_hub_unlink_memories(r: &mut Rec) {
    r.case(json!({ "linkId": "$link.gd" }));
    r.effects(r.links_of("m.delta"));
    r.case(json!({ "linkId": "$link.gd" }));
}

fn rec_hub_list_memory_links(r: &mut Rec) {
    r.case(json!({ "memoryId": "$m.delta" }));
    r.case(json!({ "memoryId": "$m.alpha" }));
    r.case(json!({ "memoryId": "missing" }));
}

fn rec_hub_related_memories(r: &mut Rec) {
    r.case(json!({ "memoryId": "$m.gamma", "depth": null }));
    r.case(json!({ "memoryId": "$m.gamma", "depth": 2 }));
    r.case(json!({ "memoryId": "$m.gamma", "depth": 0 }));
    r.case(json!({ "memoryId": "$m.alpha", "depth": 3 }));
    r.case(json!({ "memoryId": "missing", "depth": 1 }));
}

fn rec_hub_memories_for_topic(r: &mut Rec) {
    for query in ["checkout", "hub", "zzz", ""] {
        r.case(json!({ "query": query }));
    }
}

fn rec_hub_suggest_links_for_memory(r: &mut Rec) {
    r.case(json!({ "memoryId": "$m.alpha", "limit": null }));
    r.case(json!({ "memoryId": "$m.gamma", "limit": 5 }));
    r.case(json!({ "memoryId": "$m.alpha", "limit": 0 }));
    r.case(json!({ "memoryId": "missing", "limit": null }));
}

fn rec_hub_apply_link_suggestions(r: &mut Rec) {
    for mode in ["off", "suggest"] {
        r.case(json!({ "memoryId": "$m.alpha", "mode": mode, "limit": null }));
        r.effects(r.links_of("m.alpha"));
    }
    r.case(json!({ "memoryId": "$m.alpha", "mode": "auto", "limit": null }));
    r.effects(r.links_of("m.alpha"));
    r.note("auto links only candidates scoring >= 0.35; beta scores 0.3, so nothing is linked");
    r.setup(cmd_bind(
        "hub_write_memory",
        json!({ "args": {
            "tier": "short_term", "scope": "global", "agent": "gemini", "workspace": null,
            "title": "Checkout retry policy",
            "body": "Retry the checkout payment call three times with exponential backoff.",
            "tags": ["checkout", "retry-policy"],
        }}),
        "m.twin",
    ));
    r.case(json!({ "memoryId": "$m.alpha", "mode": "auto", "limit": null }));
    r.effects(r.links_of("m.alpha"));
    r.note("candidates at or above 0.35 get a link with created_by system:auto-link; all candidates are returned. Fixtures keep at most one shared tag per pair: the shared-tag list comes from a HashSet and its order is not stable");
    r.case(json!({ "memoryId": "$m.alpha", "mode": "always", "limit": null }));
    r.case(json!({ "memoryId": "missing", "mode": "suggest", "limit": null }));
    r.case(json!({ "memoryId": "missing", "mode": "off", "limit": null }));
    r.note("off returns before the memory is looked up");
}

fn rec_search_semantic_or_hybrid(r: &mut Rec) {
    let n = Value::Null;
    let cases = [
        search_input(
            "checkout payment retry",
            n.clone(),
            n.clone(),
            n.clone(),
            n.clone(),
        ),
        search_input(
            "release notes",
            json!(5),
            n.clone(),
            json!("episodic"),
            n.clone(),
        ),
        search_input(
            "hub database",
            json!(1),
            json!("global"),
            n.clone(),
            n.clone(),
        ),
        search_input(
            "flaky test",
            n.clone(),
            n.clone(),
            n.clone(),
            json!("/work/beta"),
        ),
        search_input(
            "scratch note superseded",
            n.clone(),
            n.clone(),
            n.clone(),
            n.clone(),
        ),
        search_input("checkout", n.clone(), n.clone(), n.clone(), n.clone()),
        search_input("   ", n.clone(), n.clone(), n.clone(), n.clone()),
        search_input("x", n.clone(), json!("team"), n.clone(), n.clone()),
        search_input("x", n.clone(), n.clone(), json!("long"), n.clone()),
    ];
    for input in cases {
        r.case(input);
        r.test_hash();
    }
}

fn rec_hub_reindex_memory_vectors(r: &mut Rec) {
    r.case(json!({}));
    r.setup(json!({ "op": "sql.insert_memory_without_vector", "args": {
        "id": "00000000-0000-4000-8000-000000000001", "tier": "semantic",
        "title": "Legacy row", "body": "Written before memory vectors existed.",
        "created_at": "2026-01-01T00:00:00Z",
    }}));
    r.case(json!({}));
    r.test_hash();
    r.case(json!({}));
}

// ── messaging commands ─────────────────────────────────────────────────────

fn rec_hub_send_message(r: &mut Rec) {
    let send = |from: &str, to: &str, kind: Value, subject: Value, body: &str| {
        json!({ "args": {
            "from": from, "to": to, "kind": kind, "subject": subject,
            "workspace": null, "task": null, "body": body,
        }})
    };
    r.case(send(
        "human",
        "claude",
        Value::Null,
        json!("channel:general"),
        "Lunch at noon.",
    ));
    r.case(send(
        "claude",
        "kimi",
        json!("handoff"),
        Value::Null,
        "Over to you.",
    ));
    r.note("unknown agents are upserted on send");
    r.case(send(
        "human",
        "team",
        Value::Null,
        Value::Null,
        "Team-wide note.",
    ));
    let all = r.store.list_messages(None, None).unwrap();
    let team_subject = all
        .iter()
        .find(|m| m.body == "Team-wide note.")
        .and_then(|m| m.subject.clone())
        .unwrap();
    let fan_out = r.messages_with_subject(&team_subject);
    r.effects(json!({ "fan_out": fan_out }));
    r.note("to=team fans out to every enrolled member except the sender and returns the first row");
    r.case(send(
        "human",
        "claude",
        json!("wake"),
        Value::Null,
        "wake up",
    ));
    r.case(send("human", "claude", json!("shout"), Value::Null, "x"));
    r.case(send("human", "claude", Value::Null, Value::Null, "  "));
}

fn rec_hub_send_tagged_message(r: &mut Rec) {
    r.case(tagged(
        "human",
        &["claude"],
        true,
        false,
        "ship the release",
    ));
    r.note("a goal (isTask) body is rewritten to start with `/goal [GOAL]`");
    r.case(tagged("human", &["kimi"], true, false, "not on the team"));
    r.case(tagged("human", &["kimi"], false, true, "[WAKE] join us"));
    r.effects(json!({
        "kimi_wakes": val(r.store.list_wakes(Some("kimi"), false).unwrap()),
        "team": val(r.store.list_team_members().unwrap().into_iter().map(|a| a.id).collect::<Vec<_>>()),
    }));
    r.case(json!({ "args": {
        "from": "human", "to": ["gemini", "claude", "claude", "system", "human"],
        "isTask": true, "isWake": true, "subject": "tagged:release-1",
        "workspace": "/work/alpha", "task": "task-9", "sessionId": "$session", "body": "review the notes",
    }}));
    r.note("duplicates, system and the sender are dropped before the per-recipient checks");
    r.case(tagged("human", &["claude"], false, false, "neither"));
    r.case(tagged("human", &["claude"], true, false, "   "));
    r.case(tagged("human", &["system", "human"], false, true, "nobody"));
    r.case(json!({ "args": {
        "from": "human", "to": ["claude"], "isTask": true, "isWake": false, "subject": null,
        "workspace": null, "task": null, "sessionId": "missing-session", "body": "x",
    }}));
    r.setup(json!({ "op": "store.upsert_role", "args": {
        "id": "capped", "display_name": "Capped", "daily_ungated_quota": 0,
        "max_broadcast_recipients": null,
    }}));
    r.setup(json!({ "op": "store.assign_agent_role", "args": {
        "agent_id": "grok", "role_id": "capped",
    }}));
    r.case(tagged(
        "grok",
        &["claude", "gemini"],
        false,
        true,
        "over quota",
    ));
    r.note("role gate: the send is queued for approval and nothing is delivered");
    r.setup(json!({ "op": "settings.set_orchestration", "args": {
        "key": "auto_enrollment_allowed", "value": false,
    }}));
    r.case(tagged("human", &["qwen"], false, true, "please join"));
    r.setup(cmd(
        "hub_set_wake_policy",
        json!({ "policy": { "default_requires_human_gate": false, "allow_auto_wake": false }}),
    ));
    r.case(tagged("human", &["claude"], false, true, "wake denied"));
    r.note("the message is still sent; the denied wake is recorded as wake_denied_policy");
}

fn rec_hub_send_session_message(r: &mut Rec) {
    let send = |session: &str, to: &[&str], subject: Value, body: &str| {
        json!({ "args": {
            "from": "claude", "sessionId": session, "to": to, "subject": subject,
            "workspace": null, "task": null, "body": body,
        }})
    };
    r.case(send(
        "$session",
        &["grok", "claude", "system"],
        Value::Null,
        "Notes are ready.",
    ));
    r.case(send(
        "$session",
        &["grok"],
        json!("channel:session:release"),
        "Second post.",
    ));
    r.case(send(
        "$session",
        &["grok"],
        json!("channel:session:release"),
        "Third post.",
    ));
    r.note("a reused subject gets a fresh `:<uuid>` suffix");
    r.case(send("$session", &["gemini"], Value::Null, "x"));
    r.case(send("$session", &["claude"], Value::Null, "x"));
    r.case(send("missing-session", &["grok"], Value::Null, "x"));
    r.case(send("$session", &["grok"], Value::Null, " "));
}

fn rec_hub_list_tagged_send_outcomes(r: &mut Rec) {
    r.setup(cmd(
        "hub_send_tagged_message",
        json!({ "args": {
            "from": "human", "to": ["claude", "kimi"], "isTask": true, "isWake": false,
            "subject": "tagged:release-2", "workspace": null, "task": null, "sessionId": null,
            "body": "cut the branch",
        }}),
    ));
    r.case(json!({ "subject": "tagged:release-2" }));
    r.case(json!({ "subject": "tagged:unknown" }));
}

fn rec_hub_poll_messages(r: &mut Rec) {
    r.case(json!({ "to": "claude", "markAcked": false }));
    r.case(json!({ "to": "claude", "markAcked": null }));
    r.case(json!({ "to": "claude", "markAcked": null }));
    r.case(json!({ "to": "nobody", "markAcked": true }));
}

fn rec_hub_list_messages(r: &mut Rec) {
    r.case(json!({ "to": null, "status": null }));
    r.case(json!({ "to": "claude", "status": null }));
    r.setup(cmd(
        "hub_set_message_status",
        json!({ "id": "$msg.post", "status": "done" }),
    ));
    r.case(json!({ "to": null, "status": "done" }));
    r.case(json!({ "to": null, "status": "bogus" }));
}

fn rec_hub_mark_read(r: &mut Rec) {
    r.case(json!({ "agent": "claude", "scope": "channel:general" }));
    r.case(json!({ "agent": "claude", "scope": "channel:general" }));
    r.case(json!({ "agent": "", "scope": "channel:general" }));
    r.case(json!({ "agent": "claude", "scope": "  " }));
}

fn rec_hub_list_read_markers(r: &mut Rec) {
    r.case(json!({ "scope": "channel:general" }));
    r.setup(cmd(
        "hub_mark_read",
        json!({ "agent": "grok", "scope": "channel:general" }),
    ));
    r.setup(cmd(
        "hub_mark_read",
        json!({ "agent": "claude", "scope": "channel:general" }),
    ));
    r.setup(cmd(
        "hub_mark_read",
        json!({ "agent": "claude", "scope": "dm-grok" }),
    ));
    r.case(json!({ "scope": "channel:general" }));
    r.case(json!({ "scope": "dm-grok" }));
}

fn rec_hub_list_channels(r: &mut Rec) {
    r.case(json!({}));
    r.setup(cmd("hub_delete_channel", json!({ "id": "design-review" })));
    r.case(json!({}));
}

fn rec_hub_create_channel(r: &mut Rec) {
    r.case(json!({ "name": "Ops Room", "topic": "  Incidents  " }));
    r.case(json!({ "name": "#release_train--v2", "topic": null }));
    r.case(json!({ "name": "general", "topic": null }));
    r.case(json!({ "name": "design review", "topic": null }));
    r.case(json!({ "name": "dm-alerts", "topic": null }));
    r.case(json!({ "name": "session-x", "topic": null }));
    r.case(json!({ "name": "!!!", "topic": null }));
    r.case(json!({ "name": "a".repeat(41), "topic": null }));
    r.setup(cmd("hub_delete_channel", json!({ "id": "design-review" })));
    r.case(json!({ "name": "Design-Review", "topic": "   " }));
    r.note("re-creating a deleted channel revives the row with a new created_at");
}

fn rec_hub_delete_channel(r: &mut Rec) {
    r.case(json!({ "id": "#Design Review" }));
    r.case(json!({ "id": "design-review" }));
    r.case(json!({ "id": "general" }));
    r.case(json!({ "id": "" }));
}

fn rec_hub_list_channel_messages(r: &mut Rec) {
    r.case(json!({ "channel": "general", "limit": null }));
    r.case(json!({ "channel": " channel:general ", "limit": 2 }));
    r.case(json!({ "channel": "general", "limit": 0 }));
    r.note("limit is clamped to 1..=200");
    r.case(json!({ "channel": "gen", "limit": null }));
    r.case(json!({ "channel": "  ", "limit": null }));
}

fn rec_hub_list_message_memories(r: &mut Rec) {
    r.case(json!({ "messageId": "$msg.dm" }));
    r.setup(cmd_bind(
        "hub_send_message",
        json!({ "args": {
            "from": "human", "to": "grok", "kind": null, "subject": null, "workspace": null,
            "task": null,
            "body": "See [Memory #${p8:m.beta}], [Memory #deadbeef] and [Memory #${p8:m.beta}].",
        }}),
        "msg.ref",
    ));
    r.case(json!({ "messageId": "$msg.ref" }));
    r.note(
        "8-char prefixes resolve when unique; unknown references are dropped; repeats count once",
    );
    r.case(json!({ "messageId": "$msg.post" }));
    r.case(json!({ "messageId": "missing" }));
}

fn rec_hub_list_team_members(r: &mut Rec) {
    r.case(json!({}));
    r.setup(cmd(
        "hub_set_team_member",
        json!({ "id": "claude", "enrolled": false }),
    ));
    r.case(json!({}));
}

fn rec_hub_set_team_member(r: &mut Rec) {
    r.case(json!({ "id": "kimi", "enrolled": true }));
    r.case(json!({ "id": "claude", "enrolled": false }));
    r.case(json!({ "id": "nobody", "enrolled": true }));
}

fn rec_hub_create_work_session(r: &mut Rec) {
    let q = |name: &str, members: Value, ws: Value| json!({ "name": name, "memberIds": members, "workspaceId": ws });
    r.case(q("  Bug bash  ", json!(["gemini", "claude"]), Value::Null));
    r.case(q("Whole team", Value::Null, Value::Null));
    r.note("memberIds null copies the current team roster");
    r.case(q("Scoped", json!([]), json!("$ws.alpha")));
    r.case(q("   ", Value::Null, Value::Null));
    r.case(q(&"n".repeat(121), Value::Null, Value::Null));
    r.case(q("Ghost", json!(["nobody"]), Value::Null));
    r.case(q("Blank member", json!([" "]), Value::Null));
    r.case(q("Nowhere", Value::Null, json!("missing-workspace")));
    r.effects(val(r.store.list_work_sessions().unwrap().len()));
    r.note("effects: session count; failed creates leave no row");
}

fn rec_hub_list_work_sessions(r: &mut Rec) {
    r.case(json!({}));
    r.setup(cmd(
        "hub_create_work_session",
        json!({ "name": "Scoped", "memberIds": ["gemini"], "workspaceId": "$ws.alpha" }),
    ));
    r.case(json!({}));
    r.note("newest first");
}

fn rec_hub_add_work_session_member(r: &mut Rec) {
    r.case(json!({ "sessionId": "$session", "agentId": "gemini" }));
    r.case(json!({ "sessionId": "$session", "agentId": "gemini" }));
    r.case(json!({ "sessionId": "missing", "agentId": "gemini" }));
    r.case(json!({ "sessionId": "$session", "agentId": "nobody" }));
}

fn rec_hub_request_team_wakes(r: &mut Rec) {
    let q = |from: &str, gate: Value| json!({ "from": from, "reason": "standup", "messageId": "$msg.team.0", "humanGate": gate });
    r.case(q("human", Value::Null));
    r.case(q("human", Value::Null));
    r.note("a matching pending wake is returned instead of a new row");
    r.case(q("claude", json!(true)));
    r.setup(cmd(
        "hub_set_wake_policy",
        json!({ "policy": { "default_requires_human_gate": false, "allow_auto_wake": false }}),
    ));
    r.case(json!({ "from": "human", "reason": "fresh", "messageId": null, "humanGate": false }));
}

fn rec_hub_request_wake(r: &mut Rec) {
    r.case(json!({ "target": "claude", "reason": "review", "messageId": "$msg.dm", "humanGate": null }));
    let wakes = r.store.list_wakes(Some("claude"), false).unwrap();
    let file = r.wake_file(&wakes[0].id);
    r.effects(json!({ "wake_file": file }));
    r.note(
        "default policy forces requires_human_gate; a side-channel file wake/<id>.json is written",
    );
    r.case(json!({ "target": "claude", "reason": "review", "messageId": "$msg.dm", "humanGate": null }));
    r.case(json!({ "target": "newbie", "reason": null, "messageId": null, "humanGate": true }));
    r.effects(val(r
        .store
        .list_agents()
        .unwrap()
        .into_iter()
        .find(|a| a.id == "newbie")));
    r.setup(cmd(
        "hub_set_wake_policy",
        json!({ "policy": { "default_requires_human_gate": false, "allow_auto_wake": true }}),
    ));
    r.case(json!({ "target": "grok", "reason": "auto", "messageId": null, "humanGate": false }));
    r.setup(cmd(
        "hub_set_wake_policy",
        json!({ "policy": { "default_requires_human_gate": false, "allow_auto_wake": false }}),
    ));
    r.case(
        json!({ "target": "grok", "reason": "auto again", "messageId": null, "humanGate": false }),
    );
    r.case(json!({ "target": "grok", "reason": "gated", "messageId": null, "humanGate": true }));
}

fn rec_hub_list_wakes(r: &mut Rec) {
    r.case(json!({ "target": null, "pendingOnly": null }));
    r.setup(cmd_bind(
        "hub_request_wake",
        json!({ "target": "claude", "reason": "one", "messageId": null, "humanGate": null }),
        "wake.c",
    ));
    r.setup(cmd(
        "hub_request_wake",
        json!({ "target": "grok", "reason": "two", "messageId": null, "humanGate": null }),
    ));
    r.setup(cmd(
        "hub_resolve_wake",
        json!({ "id": "$wake.c", "status": "delivered" }),
    ));
    r.case(json!({ "target": null, "pendingOnly": null }));
    r.case(json!({ "target": "claude", "pendingOnly": false }));
    r.case(json!({ "target": null, "pendingOnly": true }));
}

fn rec_hub_export_markdown(r: &mut Rec) {
    r.case(json!({}));
    let path = r.root.join("markdown").join("shared_memory.md");
    let text = r.read_file(&path.display().to_string());
    r.effects(json!({ "shared_memory.md": text }));
    r.setup(json!({ "op": "settings.set_orchestration", "args": {
        "key": "export_enabled", "value": false,
    }}));
    r.case(json!({}));
}

fn rec_hub_export_markdown_git(r: &mut Rec) {
    r.case(json!({ "message": null }));
    r.note("the fixture hub is outside any Git work tree, so no commit is attempted");
    r.case(json!({ "message": "docs: refresh export" }));
    r.setup(json!({ "op": "settings.set_orchestration", "args": {
        "key": "export_enabled", "value": false,
    }}));
    r.case(json!({ "message": null }));
}

fn rec_hub_append_journal(r: &mut Rec) {
    r.case(json!({ "agent": "claude", "entry": "Finished the retry review." }));
    r.case(json!({ "agent": "claude", "entry": "Second entry." }));
    let path = r.root.join("journals").join("claude").join("journal.md");
    let text = r.read_file(&path.display().to_string());
    r.effects(json!({ "journal.md": text }));
    r.case(json!({ "agent": "claude", "entry": "  " }));
}

fn rec_hub_data_dir(r: &mut Rec) {
    r.case(json!({}));
}

fn rec_hub_purge_stale_memories(r: &mut Rec) {
    r.case(json!({}));
    r.case(json!({}));
}

fn rec_hub_age_out_short_term(r: &mut Rec) {
    r.case(json!({ "hours": null }));
    r.case(json!({ "hours": -1 }));
    r.case(json!({ "hours": 0 }));
    r.effects(json!({ "memories": r.all_memories() }));
}

fn rec_hub_set_message_status(r: &mut Rec) {
    r.case(json!({ "id": "$msg.dm", "status": "acked" }));
    r.case(json!({ "id": "$msg.dm", "status": "pending" }));
    r.note("acked_at is kept when the status goes back to pending");
    r.case(json!({ "id": "$msg.post", "status": "done" }));
    r.case(json!({ "id": "$msg.post", "status": "cancelled" }));
    r.case(json!({ "id": "$msg.post", "status": "read" }));
    r.case(json!({ "id": "missing", "status": "done" }));
}

fn rec_hub_update_message(r: &mut Rec) {
    r.case(json!({ "id": "$msg.team.1", "body": "Standup moved to 10:30." }));
    r.note("a subject with two or more colons groups every copy of the broadcast");
    r.case(json!({ "id": "$msg.dm", "body": "Please review it today." }));
    r.note("legacy grouping: same sender, body, subject and created_at second");
    r.case(json!({ "id": "$msg.post", "body": "edited" }));
    r.case(json!({ "id": "missing", "body": "edited" }));
    r.case(json!({ "id": "$msg.dm", "body": "  " }));
}

fn rec_hub_delete_message(r: &mut Rec) {
    r.case(json!({ "id": "$msg.team.2" }));
    let fan_out = r.messages_with_subject("channel:general:standup");
    r.effects(fan_out);
    r.case(json!({ "id": "$msg.dm" }));
    let dm = r.message("msg.dm");
    r.effects(dm);
    r.case(json!({ "id": "$msg.post" }));
    r.case(json!({ "id": "missing" }));
}

fn rec_hub_resolve_wake(r: &mut Rec) {
    r.setup(cmd_bind(
        "hub_request_wake",
        json!({ "target": "claude", "reason": "review", "messageId": null, "humanGate": null }),
        "wake",
    ));
    r.case(json!({ "id": "$wake", "status": "delivered" }));
    let wake_id = r.sym("wake");
    r.effects(json!({
        "wakes": val(r.store.list_wakes(None, false).unwrap()),
        "audit": val(r.store.list_audit_events(false).unwrap()),
        "wake_file": r.wake_file(&wake_id),
    }));
    r.note("a pending -> terminal change of a human-gated wake writes one wake.resolved audit row and removes the side-channel file");
    r.case(json!({ "id": "$wake", "status": "delivered" }));
    r.case(json!({ "id": "$wake", "status": "pending" }));
    r.case(json!({ "id": "$wake", "status": "cancelled" }));
    r.effects(json!({ "audit_rows": r.store.list_audit_events(false).unwrap().len() }));
    r.note("re-resolving after a reset adds no second audit row");
    r.case(json!({ "id": "$wake", "status": "snoozed" }));
    r.case(json!({ "id": "missing", "status": "delivered" }));
}

fn audit_seed(r: &mut Rec) {
    r.setup(cmd(
        "hub_send_tagged_message",
        tagged("human", &["claude"], false, true, "wake for audit"),
    ));
    r.setup(cmd_bind(
        "hub_list_wakes",
        json!({ "target": "claude", "pendingOnly": true }),
        "wakes",
    ));
    r.setup(cmd(
        "hub_resolve_wake",
        json!({ "id": "$wakes.0", "status": "delivered" }),
    ));
    r.setup(cmd_bind(
        "hub_list_audit_events",
        json!({ "pendingOnly": null }),
        "audit",
    ));
}

fn rec_hub_list_audit_events(r: &mut Rec) {
    r.case(json!({ "pendingOnly": null }));
    audit_seed(r);
    r.case(json!({ "pendingOnly": null }));
    r.setup(cmd("hub_approve_audit", json!({ "id": "$audit.0" })));
    r.case(json!({ "pendingOnly": true }));
    r.case(json!({ "pendingOnly": false }));
}

fn rec_audit_status(r: &mut Rec) {
    audit_seed(r);
    r.case(json!({ "id": "$audit.1" }));
    r.effects(val(r.store.list_audit_events(false).unwrap()));
    r.case(json!({ "id": "$audit.1" }));
    r.note("setting the same status again succeeds");
    r.case(json!({ "id": "missing" }));
}

fn rec_hub_get_wake_policy(r: &mut Rec) {
    r.case(json!({}));
    r.setup(cmd(
        "hub_set_wake_policy",
        json!({ "policy": { "default_requires_human_gate": false, "allow_auto_wake": true }}),
    ));
    r.case(json!({}));
    r.setup(json!({ "op": "sql.set_meta", "args": { "key": "wake_policy", "value": "{not json" }}));
    r.case(json!({}));
}

fn rec_hub_set_wake_policy(r: &mut Rec) {
    r.case(json!({ "policy": { "default_requires_human_gate": false, "allow_auto_wake": false }}));
    let policy = val(r.store.get_wake_policy().unwrap());
    r.effects(policy);
    r.case(json!({ "policy": { "default_requires_human_gate": true, "allow_auto_wake": true }}));
}

fn rec_hub_tagged_send_counts(r: &mut Rec) {
    r.case(json!({}));
    r.setup(cmd(
        "hub_send_tagged_message",
        tagged("human", &["claude"], true, false, "goal one"),
    ));
    r.setup(cmd(
        "hub_send_tagged_message",
        tagged("human", &["grok"], false, true, "wake one"),
    ));
    r.setup(cmd(
        "hub_send_tagged_message",
        tagged("human", &["gemini"], true, true, "goal and wake"),
    ));
    r.setup(cmd(
        "hub_send_tagged_message",
        tagged("human", &["kimi"], true, false, "refused"),
    ));
    r.case(json!({}));
    r.note("a send that is both a goal and a wake counts once in tasks; refusals are not counted");
}

fn run(command: &'static str, body: fn(&mut Rec)) {
    let mut rec = Rec::new(command);
    body(&mut rec);
    rec.finish();
}

macro_rules! golden {
    ($($name:ident => $body:ident),* $(,)?) => {
        $(
            #[test]
            fn $name() {
                run(stringify!($name), $body);
            }
        )*
    };
}

golden! {
    hub_consolidate_memories => rec_hub_consolidate_memories,
    hub_write_memory => rec_hub_write_memory,
    hub_update_memory => rec_hub_update_memory,
    hub_list_memories => rec_hub_list_memories,
    hub_search_memories => rec_hub_search_memories,
    hub_mark_memory_stale => rec_hub_mark_memory_stale,
    hub_delete_memory => rec_hub_delete_memory,
    hub_promote_memory => rec_hub_promote_memory,
    hub_compact_short_term => rec_hub_compact_short_term,
    hub_link_memories => rec_hub_link_memories,
    hub_unlink_memories => rec_hub_unlink_memories,
    hub_list_memory_links => rec_hub_list_memory_links,
    hub_related_memories => rec_hub_related_memories,
    hub_memories_for_topic => rec_hub_memories_for_topic,
    hub_suggest_links_for_memory => rec_hub_suggest_links_for_memory,
    hub_apply_link_suggestions => rec_hub_apply_link_suggestions,
    hub_search_memories_semantic => rec_search_semantic_or_hybrid,
    hub_search_memories_hybrid => rec_search_semantic_or_hybrid,
    hub_reindex_memory_vectors => rec_hub_reindex_memory_vectors,
    hub_send_message => rec_hub_send_message,
    hub_send_tagged_message => rec_hub_send_tagged_message,
    hub_send_session_message => rec_hub_send_session_message,
    hub_list_tagged_send_outcomes => rec_hub_list_tagged_send_outcomes,
    hub_poll_messages => rec_hub_poll_messages,
    hub_list_messages => rec_hub_list_messages,
    hub_mark_read => rec_hub_mark_read,
    hub_list_read_markers => rec_hub_list_read_markers,
    hub_list_channels => rec_hub_list_channels,
    hub_create_channel => rec_hub_create_channel,
    hub_delete_channel => rec_hub_delete_channel,
    hub_list_channel_messages => rec_hub_list_channel_messages,
    hub_list_message_memories => rec_hub_list_message_memories,
    hub_list_team_members => rec_hub_list_team_members,
    hub_set_team_member => rec_hub_set_team_member,
    hub_create_work_session => rec_hub_create_work_session,
    hub_list_work_sessions => rec_hub_list_work_sessions,
    hub_add_work_session_member => rec_hub_add_work_session_member,
    hub_request_team_wakes => rec_hub_request_team_wakes,
    hub_request_wake => rec_hub_request_wake,
    hub_list_wakes => rec_hub_list_wakes,
    hub_export_markdown => rec_hub_export_markdown,
    hub_export_markdown_git => rec_hub_export_markdown_git,
    hub_append_journal => rec_hub_append_journal,
    hub_data_dir => rec_hub_data_dir,
    hub_purge_stale_memories => rec_hub_purge_stale_memories,
    hub_age_out_short_term => rec_hub_age_out_short_term,
    hub_set_message_status => rec_hub_set_message_status,
    hub_update_message => rec_hub_update_message,
    hub_delete_message => rec_hub_delete_message,
    hub_resolve_wake => rec_hub_resolve_wake,
    hub_list_audit_events => rec_hub_list_audit_events,
    hub_approve_audit => rec_audit_status,
    hub_quarantine_audit => rec_audit_status,
    hub_get_wake_policy => rec_hub_get_wake_policy,
    hub_set_wake_policy => rec_hub_set_wake_policy,
    hub_tagged_send_counts => rec_hub_tagged_send_counts,
}

/// The seed every fixture starts from, normalized first in every file.
#[test]
fn seed_manifest() {
    let rec = Rec::new("_seed");
    let seed = json!({
        "description": "Store state each store_memory fixture starts from. Built by \
            golden_rec::store_memory::Rec::seed on a fresh hub; every fixture normalizes \
            this manifest first, so <uuid:N> and <ts:N> labels below mean the same \
            records in every file.",
        "embedder": "test-hash (cfg(test)); semantic/hybrid scores are not MiniLM scores",
        "manifest": rec.seed.clone(),
    });
    check_or_record(AREA, "_seed.json", &seed);
}
