//! Golden recorder, lane P1 unit `parsers` (docs/planning/dashboard-migration.md §7).
//! Writes only fixtures/golden/parsers/. Filled in by the unit's worker.
//!
//! Every fixture is `{ "cases": [ { "name", "input", "output" } ] }`. Inputs are the
//! synthetic strings the existing unit tests use (plus a few extra synthetic lines that
//! exercise documented branches); outputs are what the Rust parser returns for them.
//!
//! * Transcript capture fixtures (`capture_<harness>.json`) describe the files laid out
//!   under a scratch root (`input.files`, paths relative to that root), any session
//!   registrations made first, and one or more capture polls. The output is each
//!   poll's outcome plus the `provider.usage` audit rows the polls recorded. Message
//!   ids, clock readings and the random uuid ending a capture `subject` are blanked
//!   (`<id>`, `<created_at>`, `...:capture:<uuid>`); the scratch root
//!   is `<tmp>`.
//! * Spend fixtures (`spend_<harness>.json`) record the per-turn usage extraction,
//!   including the durable `usage_key` the dedup table stores.
//! * Quota fixtures (`quota_<provider>.json`) record pure parsing of recorded or
//!   contract-shaped response bodies and local accounting files. `fetched_at` is the
//!   wall clock and is replaced by `<fetched_at>`.
//! * Health fixtures (`health.json`) record the pure `*_with` / `*_from` probes.
//!   `checkedAt` is replaced by `<checked_at>`.
//!
//! No network, no real home files: every adapter is driven through its injectable
//! `*_from` / `*_with` entry point.

use crate::harness;
use hub::golden::check_or_record;
use hub::HubStore;
use serde_json::{json, Value};
use std::fs;
use std::path::Path;
use std::time::{Duration, UNIX_EPOCH};

const AREA: &str = "parsers";

// ---------------------------------------------------------------------------
// Shared helpers
// ---------------------------------------------------------------------------

/// One synthetic file of a scenario, relative to the scenario root.
#[derive(Clone)]
struct InFile {
    path: String,
    content: String,
    /// Fixed modification time (UNIX seconds) when the parser orders by mtime or
    /// puts the file version into a key.
    mtime: Option<u64>,
}

fn file(path: impl Into<String>, content: impl Into<String>) -> InFile {
    InFile {
        path: path.into(),
        content: content.into(),
        mtime: None,
    }
}

fn file_at(path: impl Into<String>, content: impl Into<String>, mtime: u64) -> InFile {
    InFile {
        path: path.into(),
        content: content.into(),
        mtime: Some(mtime),
    }
}

/// JSONL body: each line followed by `\n`, the way the unit tests write it.
fn jsonl(lines: &[&str]) -> String {
    let mut out = String::new();
    for line in lines {
        out.push_str(line);
        out.push('\n');
    }
    out
}

fn write_files(root: &Path, files: &[InFile]) {
    for f in files {
        let path = root.join(&f.path);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(&path, &f.content).unwrap();
        if let Some(mtime) = f.mtime {
            let handle = fs::File::options().write(true).open(&path).unwrap();
            handle
                .set_modified(UNIX_EPOCH + Duration::from_secs(mtime))
                .unwrap();
        }
    }
}

fn files_json(files: &[InFile]) -> Value {
    Value::Array(
        files
            .iter()
            .map(|f| {
                let mut v = json!({"path": f.path, "content": f.content});
                if let Some(mtime) = f.mtime {
                    v["mtime"] = json!(mtime);
                }
                v
            })
            .collect(),
    )
}

/// Replace machine paths (scratch dirs, `$HOME`) in every string.
struct Paths(Vec<(String, String)>);

impl Paths {
    fn new() -> Self {
        let mut paths = Vec::new();
        if let Ok(home) = std::env::var("HOME") {
            if !home.is_empty() {
                paths.push((home, "<home>".to_string()));
            }
        }
        Paths(paths)
    }

    fn add(&mut self, prefix: &Path, label: &str) {
        self.0
            .push((prefix.to_string_lossy().into_owned(), label.to_string()));
        self.0.sort_by(|a, b| b.0.len().cmp(&a.0.len()));
    }

    fn apply(&self, value: Value) -> Value {
        match value {
            Value::String(s) => {
                let mut out = s;
                for (prefix, label) in &self.0 {
                    out = out.replace(prefix.as_str(), label);
                }
                Value::String(out)
            }
            Value::Array(items) => Value::Array(items.into_iter().map(|v| self.apply(v)).collect()),
            Value::Object(map) => {
                Value::Object(map.into_iter().map(|(k, v)| (k, self.apply(v))).collect())
            }
            other => other,
        }
    }
}

/// Replace a string field's value with `<field>` (wall-clock and random values).
fn blank(value: &mut Value, keys: &[&str]) {
    if let Some(obj) = value.as_object_mut() {
        for key in keys {
            if obj
                .get(*key)
                .is_some_and(|v| v.is_string() || v.is_number())
            {
                obj.insert((*key).to_string(), json!(format!("<{key}>")));
            }
        }
    }
}

/// A capture outcome as JSON with message ids and clock readings blanked.
fn outcome_json(outcome: impl serde::Serialize) -> Value {
    let mut value = serde_json::to_value(outcome).unwrap();
    if let Some(captured) = value.get_mut("captured").and_then(Value::as_array_mut) {
        for record in captured {
            blank(record, &["id", "created_at", "acked_at"]);
            // `channel:session:<id>:capture:<random uuid>`: keep the stable prefix.
            if let Some(subject) = record.get("subject").and_then(Value::as_str) {
                if let Some(at) = subject.find(":capture:") {
                    let stable = format!("{}:capture:<uuid>", &subject[..at]);
                    record["subject"] = json!(stable);
                }
            }
        }
    }
    value
}

fn usage_rows(store: &HubStore) -> Vec<Value> {
    store
        .list_audit_events(false)
        .unwrap()
        .into_iter()
        .filter(|event| event.operation == "provider.usage")
        .map(|event| serde_json::from_str(&event.process_json).unwrap())
        .collect()
}

fn turn_json(turn: &harness::spend::HarnessTurnUsage) -> Value {
    json!({
        "provider": turn.provider,
        "actor_agent": turn.actor_agent,
        "text": turn.text,
        "model": turn.model,
        "prompt_tokens": turn.prompt_tokens,
        "completion_tokens": turn.completion_tokens,
        "cache_tokens": turn.cache_tokens,
        "usage_key": turn.usage_key,
    })
}

fn record(name: &str, cases: Vec<Value>) {
    check_or_record(AREA, name, &json!({ "cases": cases }));
}

// ---------------------------------------------------------------------------
// Transcript capture scenarios
// ---------------------------------------------------------------------------

/// A session registration made in the store before the first poll.
struct Reg {
    workspace: &'static str,
    disk_session_id: String,
    managed: bool,
}

fn reg(workspace: &'static str, disk_session_id: &str) -> Reg {
    Reg {
        workspace,
        disk_session_id: disk_session_id.to_string(),
        managed: false,
    }
}

fn managed(workspace: &'static str, disk_session_id: &str) -> Reg {
    Reg {
        workspace,
        disk_session_id: disk_session_id.to_string(),
        managed: true,
    }
}

/// One capture call. `write` files are (re)written just before it.
struct Poll {
    write: Vec<InFile>,
    disk_session_id: Option<String>,
    hub_session_id: Option<String>,
}

fn poll(disk: Option<&str>, hub_session: Option<&str>) -> Poll {
    Poll {
        write: Vec::new(),
        disk_session_id: disk.map(str::to_string),
        hub_session_id: hub_session.map(str::to_string),
    }
}

fn poll_after(write: Vec<InFile>, disk: Option<&str>, hub_session: Option<&str>) -> Poll {
    Poll {
        write,
        disk_session_id: disk.map(str::to_string),
        hub_session_id: hub_session.map(str::to_string),
    }
}

struct Scenario {
    name: &'static str,
    workspace: &'static str,
    files: Vec<InFile>,
    register: Vec<Reg>,
    polls: Vec<Poll>,
}

/// Calls one harness's capture entry point. Arguments: scratch root, store,
/// workspace, disk session id, hub session id. Returns the outcome as JSON.
type CaptureFn<'a> =
    &'a dyn Fn(&Path, &HubStore, &Path, Option<&str>, Option<&str>) -> Result<Value, String>;

fn run_capture(harness_id: &str, scenario: Scenario, capture: CaptureFn<'_>) -> Value {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path().join("root");
    fs::create_dir_all(&root).unwrap();
    let store = HubStore::open(tmp.path().join("hub")).unwrap();
    let mut paths = Paths::new();
    paths.add(&root, "<root>");
    paths.add(tmp.path(), "<tmp>");

    write_files(&root, &scenario.files);
    for r in &scenario.register {
        if r.managed {
            store
                .register_managed_harness_session(harness_id, r.workspace, &r.disk_session_id, 1234)
                .unwrap();
        } else {
            store
                .register_harness_session(harness_id, r.workspace, &r.disk_session_id, None)
                .unwrap();
        }
    }

    let workspace = Path::new(scenario.workspace);
    let mut polls_in = Vec::new();
    let mut polls_out = Vec::new();
    for p in &scenario.polls {
        write_files(&root, &p.write);
        let mut input = json!({
            "disk_session_id": p.disk_session_id,
            "hub_session_id": p.hub_session_id,
        });
        if !p.write.is_empty() {
            input["write"] = files_json(&p.write);
        }
        polls_in.push(input);
        let result = capture(
            &root,
            &store,
            workspace,
            p.disk_session_id.as_deref(),
            p.hub_session_id.as_deref(),
        );
        polls_out.push(match result {
            Ok(outcome) => json!({ "ok": outcome }),
            Err(error) => json!({ "err": error }),
        });
    }

    let registration = store
        .get_harness_session(harness_id, scenario.workspace)
        .unwrap()
        .map(|row| {
            json!({
                "disk_session_id": row.disk_session_id,
                "mode": row.mode,
                "state": row.state,
            })
        });

    json!({
        "name": scenario.name,
        "input": {
            "workspace": scenario.workspace,
            "files": files_json(&scenario.files),
            "register": scenario.register.iter().map(|r| json!({
                "harness": harness_id,
                "workspace": r.workspace,
                "disk_session_id": r.disk_session_id,
                "managed": r.managed,
            })).collect::<Vec<_>>(),
            "polls": polls_in,
        },
        "output": paths.apply(json!({
            "polls": polls_out,
            "usage_rows": usage_rows(&store),
            "registration": registration,
        })),
    })
}

fn capture_cases(harness_id: &str, scenarios: Vec<Scenario>, capture: CaptureFn<'_>) -> Vec<Value> {
    scenarios
        .into_iter()
        .map(|s| run_capture(harness_id, s, capture))
        .collect()
}

// --- Claude ----------------------------------------------------------------

fn claude_dir(workspace: &str) -> String {
    harness::claude::encode_workspace_dir_name(Path::new(workspace))
}

#[test]
fn capture_claude() {
    const WS: &str = "/fake/workspace";
    let dir = claude_dir(WS);
    let scenarios = vec![
        Scenario {
            name: "extracts_only_assistant_text_blocks_not_thinking_or_tool_use",
            workspace: WS,
            files: vec![file(
                format!("{dir}/session-1.jsonl"),
                jsonl(&[
                    r#"{"type":"system","uuid":"a"}"#,
                    r#"{"type":"user","message":{"role":"user","content":"hi"}}"#,
                    r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"thinking","thinking":"pondering"}]}}"#,
                    r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"tool_use","name":"Read"}]}}"#,
                    r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"Here is the review."}]}}"#,
                ]),
            )],
            register: vec![],
            polls: vec![
                poll(Some("session-1"), Some("hub-sess")),
                poll(Some("session-1"), Some("hub-sess")),
            ],
        },
        Scenario {
            name: "capture_records_spend_for_duplicate_text_and_tool_only_responses",
            workspace: WS,
            files: vec![file(
                format!("{dir}/disk-1.jsonl"),
                jsonl(&[
                    r#"{"type":"assistant","message":{"id":"msg_a","role":"assistant","content":[{"type":"text","text":"same"}],"usage":{"input_tokens":1,"output_tokens":1}}}"#,
                    r#"{"type":"assistant","message":{"id":"msg_b","role":"assistant","content":[{"type":"text","text":"same"}],"usage":{"input_tokens":2,"output_tokens":1}}}"#,
                    r#"{"type":"assistant","message":{"id":"msg_c","role":"assistant","content":[{"type":"tool_use","name":"Read"}],"usage":{"input_tokens":3,"output_tokens":4}}}"#,
                ]),
            )],
            register: vec![],
            polls: vec![
                poll(Some("disk-1"), Some("hub-1")),
                poll(Some("disk-1"), Some("hub-1")),
            ],
        },
        Scenario {
            name: "capture_records_provider_usage_once_per_newly_captured_turn",
            workspace: WS,
            files: vec![file(
                format!("{dir}/spend-1.jsonl"),
                jsonl(&[
                    r#"{"type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4","content":[{"type":"text","text":"costed reply"}],"usage":{"input_tokens":10,"output_tokens":20,"cache_read_input_tokens":100}}}"#,
                ]),
            )],
            register: vec![],
            polls: vec![
                poll(Some("spend-1"), Some("hub-sess")),
                poll(Some("spend-1"), Some("hub-sess")),
            ],
        },
        Scenario {
            name: "picks_the_most_recently_modified_transcript_when_no_session_given",
            workspace: WS,
            files: vec![
                file_at(
                    format!("{dir}/older.jsonl"),
                    jsonl(&[
                        r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"older reply"}]}}"#,
                    ]),
                    1_700_000_000,
                ),
                file_at(
                    format!("{dir}/newer.jsonl"),
                    jsonl(&[
                        r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"newer reply"}]}}"#,
                    ]),
                    1_700_000_100,
                ),
            ],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "honors_an_explicit_session_id_even_if_not_the_newest_file",
            workspace: WS,
            files: vec![
                file_at(
                    format!("{dir}/older.jsonl"),
                    jsonl(&[
                        r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"older reply"}]}}"#,
                    ]),
                    1_700_000_000,
                ),
                file_at(
                    format!("{dir}/newer.jsonl"),
                    jsonl(&[
                        r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"newer reply"}]}}"#,
                    ]),
                    1_700_000_100,
                ),
            ],
            register: vec![],
            polls: vec![poll(Some("older"), None)],
        },
        Scenario {
            name: "missing_transcript_directory_reports_not_found_without_erroring",
            workspace: "/no/such/workspace",
            files: vec![],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "malformed_and_blank_lines_are_skipped_and_multiple_text_blocks_join",
            workspace: WS,
            files: vec![file(
                format!("{dir}/mixed.jsonl"),
                jsonl(&[
                    "not json",
                    "",
                    r#"{"type":"assistant","message":{"role":"assistant","content":"plain string content is not a block list"}}"#,
                    r#"{"type":"assistant","uuid":"entry-1","sessionId":"sess-x","message":{"role":"assistant","model":"claude-opus-4","content":[{"type":"text","text":"part one"},{"type":"tool_use","name":"Read"},{"type":"text","text":"part two"}],"usage":{"input_tokens":5,"output_tokens":6,"cache_creation_input_tokens":7}}}"#,
                ]),
            )],
            register: vec![],
            polls: vec![poll(Some("mixed"), Some("hub-2"))],
        },
    ];
    let cases = capture_cases(
        "claude",
        scenarios,
        &|root, store, ws, disk, hub_session| {
            harness::claude::capture_claude_session_from(root, store, ws, disk, hub_session)
                .map(outcome_json)
        },
    );
    record("capture_claude.json", cases);
}

#[test]
fn spend_claude() {
    let cases: Vec<(&str, &str, Vec<&str>, usize)> = vec![
        (
            "extracts_text_and_measured_usage_from_an_assistant_line",
            "session-1.jsonl",
            vec![
                r#"{"type":"user","message":{"role":"user","content":"hi"}}"#,
                r#"{"type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4","content":[{"type":"thinking","thinking":"pondering"},{"type":"text","text":"Here is the review."}],"usage":{"input_tokens":12,"output_tokens":34,"cache_read_input_tokens":500,"cache_creation_input_tokens":60}}}"#,
            ],
            500,
        ),
        (
            "tool_only_response_keeps_measured_usage_and_empty_reply_text",
            "tool-session.jsonl",
            vec![
                r#"{"type":"assistant","uuid":"tool-1","sessionId":"tool-session","message":{"id":"msg_tool","role":"assistant","model":"claude-sonnet-4","content":[{"type":"thinking","thinking":"look"},{"type":"tool_use","name":"Read","input":{}}],"usage":{"input_tokens":8,"output_tokens":9}}}"#,
            ],
            500,
        ),
        (
            "identical_reply_text_records_each_provider_message",
            "same-text.jsonl",
            vec![
                r#"{"type":"assistant","uuid":"msg_a","sessionId":"disk-sess","message":{"id":"msg_a","role":"assistant","model":"claude-sonnet-4","content":[{"type":"text","text":"same reply"}],"usage":{"input_tokens":11,"output_tokens":1}}}"#,
                r#"{"type":"assistant","uuid":"msg_b","sessionId":"disk-sess","message":{"id":"msg_b","role":"assistant","model":"claude-sonnet-4","content":[{"type":"text","text":"same reply"}],"usage":{"input_tokens":22,"output_tokens":1}}}"#,
            ],
            500,
        ),
        (
            "identity_falls_back_to_entry_uuid_then_line_hash",
            "fallback.jsonl",
            vec![
                r#"{"type":"assistant","uuid":"entry-only","message":{"role":"assistant","content":[{"type":"text","text":"uuid identity"}]}}"#,
                r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"line hash identity"}]}}"#,
                r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"thinking","thinking":"no usage, no text"}]}}"#,
            ],
            500,
        ),
        (
            "tail_window_reads_only_the_last_lines",
            "tail.jsonl",
            vec![
                r#"{"type":"assistant","message":{"id":"m1","role":"assistant","content":[{"type":"text","text":"outside tail"}]}}"#,
                r#"{"type":"assistant","message":{"id":"m2","role":"assistant","content":[{"type":"text","text":"inside tail"}]}}"#,
            ],
            1,
        ),
    ];
    let mut out = Vec::new();
    for (name, file_name, lines, tail) in cases {
        let tmp = tempfile::tempdir().unwrap();
        let path = tmp.path().join(file_name);
        let body = jsonl(&lines);
        fs::write(&path, &body).unwrap();
        let turns = harness::spend::claude_recent_assistant_turns(&path, tail);
        out.push(json!({
            "name": name,
            "input": {"file_name": file_name, "content": body, "tail_lines": tail},
            "output": turns.iter().map(turn_json).collect::<Vec<_>>(),
        }));
    }
    record("spend_claude.json", out);
}

// --- Codex -----------------------------------------------------------------

fn codex_rollout(name: &str, cwd: &str, session_id: &str, lines: &[&str]) -> InFile {
    let meta = format!(
        r#"{{"type":"session_meta","payload":{{"cwd":"{cwd}","session_id":"{session_id}"}}}}"#
    );
    let mut all = vec![meta.as_str()];
    all.extend_from_slice(lines);
    file(format!("2026/08/13/{name}"), jsonl(&all))
}

fn codex_snapshot(timestamp: &str, total: u32) -> String {
    json!({
        "timestamp": timestamp,
        "type": "event_msg",
        "payload": {"type": "token_count", "info": {
            "total_token_usage": {"input_tokens": total, "output_tokens": total},
            "last_token_usage": {"input_tokens": 11, "output_tokens": 11},
        }},
    })
    .to_string()
}

#[test]
fn capture_codex() {
    const WS: &str = "/tmp/c12-codex-capture";
    let snapshots = [
        codex_snapshot("2026-10-26T10:00:00Z", 11),
        codex_snapshot("2026-10-26T10:00:01Z", 11),
        codex_snapshot("2026-10-26T10:00:02Z", 22),
        codex_snapshot("2026-10-26T10:00:03Z", 22),
        codex_snapshot("2026-10-26T10:00:04Z", 11),
    ];
    let snapshot_refs: Vec<&str> = snapshots.iter().map(String::as_str).collect();
    let scenarios = vec![
        Scenario {
            name: "captures_only_assistant_output_text_and_deduplicates_polls",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-a.jsonl",
                WS,
                "disk-a",
                &[
                    r#"{"type":"response_item","payload":{"type":"message","role":"user","content":[{"type":"input_text","text":"hi"}]}}"#,
                    r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"reasoning","text":"private"},{"type":"output_text","text":"C12 is underway."}]}}"#,
                    r#"{"type":"response_item","payload":{"type":"function_call","name":"Read"}}"#,
                ],
            )],
            register: vec![],
            polls: vec![poll(None, Some("hub-a")), poll(None, Some("hub-a"))],
        },
        Scenario {
            name: "filters_by_workspace_and_explicit_disk_session_id",
            workspace: WS,
            files: vec![
                codex_rollout(
                    "rollout-a.jsonl",
                    WS,
                    "disk-a",
                    &[
                        r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"from disk-a"}]}}"#,
                    ],
                ),
                codex_rollout(
                    "rollout-b.jsonl",
                    "/tmp/c12-other-workspace",
                    "disk-b",
                    &[
                        r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"from disk-b"}]}}"#,
                    ],
                ),
            ],
            register: vec![],
            polls: vec![poll(Some("disk-b"), None), poll(Some("disk-a"), None)],
        },
        Scenario {
            name: "measured_token_count_writes_one_row_and_repoll_writes_nothing",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-measured.jsonl",
                WS,
                "measured",
                &[
                    r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"measured reply"}]}}"#,
                    r#"{"type":"event_msg","payload":{"type":"token_count","id":"evt-measured","info":{"total_token_usage":{"input_tokens":12,"output_tokens":34,"cached_input_tokens":5},"last_token_usage":{"input_tokens":1,"output_tokens":1}}}}"#,
                ],
            )],
            register: vec![],
            polls: vec![
                poll(Some("measured"), Some("hub-codex")),
                poll(Some("measured"), Some("hub-codex")),
            ],
        },
        Scenario {
            name: "missing_token_object_writes_no_usage_row",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-empty.jsonl",
                WS,
                "empty",
                &[
                    r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"no figures"}]}}"#,
                    r#"{"type":"event_msg","payload":{"type":"token_count","id":"evt-empty"}}"#,
                    r#"{"type":"event_msg","payload":{"type":"token_count","id":"evt-blank","info":{"total_token_usage":{}}}}"#,
                ],
            )],
            register: vec![],
            polls: vec![poll(Some("empty"), None)],
        },
        Scenario {
            name: "absent_token_key_stays_absent_and_partial_counts_still_record",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-partial.jsonl",
                WS,
                "partial",
                &[
                    r#"{"type":"event_msg","payload":{"type":"token_count","id":"evt-partial","info":{"total_token_usage":{"input_tokens":12}}}}"#,
                ],
            )],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "identical_reply_text_with_two_event_ids_records_twice",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-same.jsonl",
                WS,
                "same",
                &[
                    r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"same reply"}]}}"#,
                    r#"{"type":"event_msg","payload":{"type":"token_count","id":"evt-a","info":{"total_token_usage":{"input_tokens":11,"output_tokens":1}}}}"#,
                    r#"{"type":"response_item","payload":{"type":"message","role":"assistant","content":[{"type":"output_text","text":"same reply"}]}}"#,
                    r#"{"type":"event_msg","payload":{"type":"token_count","id":"evt-b","info":{"total_token_usage":{"input_tokens":22,"output_tokens":1}}}}"#,
                ],
            )],
            register: vec![],
            polls: vec![poll(None, Some("hub-same"))],
        },
        Scenario {
            name: "tool_only_line_still_records_measured_usage",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-tool.jsonl",
                WS,
                "tool",
                &[
                    r#"{"type":"response_item","payload":{"type":"function_call","name":"Read"}}"#,
                    r#"{"type":"event_msg","payload":{"type":"token_count","event_id":"tool-evt","info":{"total_token_usage":{"input_tokens":3,"output_tokens":4}}}}"#,
                ],
            )],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "repeated_snapshots_with_different_timestamps_record_no_additional_spend",
            workspace: WS,
            files: vec![codex_rollout(
                "rollout-snapshots.jsonl",
                WS,
                "snapshots",
                &snapshot_refs,
            )],
            register: vec![],
            polls: vec![
                poll(Some("snapshots"), Some("hub-snapshots")),
                poll(Some("snapshots"), Some("hub-snapshots")),
            ],
        },
    ];
    let cases = capture_cases("codex", scenarios, &|root, store, ws, disk, hub_session| {
        harness::codex::capture_codex_session_from(root, store, ws, disk, hub_session)
            .map(outcome_json)
    });
    record("capture_codex.json", cases);
}

#[test]
fn spend_codex() {
    let snapshot_first = codex_snapshot("first", 11);
    let snapshot_repeat = codex_snapshot("repeat", 11);
    let snapshot_new = codex_snapshot("new-turn", 22);
    let cases: Vec<(&str, String, Vec<usize>)> = vec![
        (
            "usage_key_uses_session_plus_event_id_or_line_hash",
            jsonl(&[
                r#"{"type":"session_meta","payload":{"session_id":"disk-key"}}"#,
                r#"{"type":"event_msg","payload":{"type":"token_count","id":42,"info":{"total_token_usage":{"output_tokens":2}}}}"#,
                r#"{"type":"event_msg","payload":{"type":"token_count","info":{"total_token_usage":{"input_tokens":8}}}}"#,
            ]),
            vec![1, 500],
        ),
        (
            "snapshot_before_the_tail_still_suppresses_a_duplicate_inside_it",
            jsonl(&[&snapshot_first, &snapshot_repeat]),
            vec![1, 500],
        ),
        (
            "snapshot_before_the_tail_then_a_new_turn",
            jsonl(&[&snapshot_first, &snapshot_repeat, &snapshot_new]),
            vec![1, 500],
        ),
        (
            "last_usage_wins_over_total_and_event_id_fallbacks",
            jsonl(&[
                r#"{"type":"session_meta","payload":{"cwd":"/w","session_id":"disk-last"}}"#,
                r#"{"type":"event_msg","payload":{"type":"token_count","event_id":"e-1","info":{"total_token_usage":{"input_tokens":100,"output_tokens":10,"cached_input_tokens":50},"last_token_usage":{"input_tokens":100,"output_tokens":10,"cached_input_tokens":50}}}}"#,
                r#"{"type":"event_msg","payload":{"type":"token_count","info":{"total_token_usage":{"input_tokens":150,"output_tokens":15,"cached_input_tokens":60},"last_token_usage":{"input_tokens":50,"output_tokens":5}}}}"#,
                r#"{"type":"event_msg","payload":{"type":"token_count","id":"e-3","info":{"total_token_usage":{"input_tokens":170,"output_tokens":20,"cached_input_tokens":60}}}}"#,
                r#"{"type":"event_msg","payload":{"type":"token_count","id":"e-4","info":{"last_token_usage":{"input_tokens":0,"output_tokens":0}}}}"#,
            ]),
            vec![500],
        ),
    ];
    let mut out = Vec::new();
    for (name, body, tails) in cases {
        let tmp = tempfile::tempdir().unwrap();
        let path = tmp.path().join("session-file.jsonl");
        fs::write(&path, &body).unwrap();
        let by_tail: Vec<Value> = tails
            .iter()
            .map(|tail| {
                let turns = harness::codex_spend::codex_measured_turns(&path, *tail);
                json!({"tail_lines": tail, "turns": turns.iter().map(turn_json).collect::<Vec<_>>()})
            })
            .collect();
        out.push(json!({
            "name": name,
            "input": {"file_name": "session-file.jsonl", "content": body},
            "output": by_tail,
        }));
    }
    record("spend_codex.json", out);
}

// --- Cursor ----------------------------------------------------------------

fn cursor_transcript(workspace: &str, chat_id: &str) -> String {
    format!(
        "{}/agent-transcripts/{chat_id}/{chat_id}.jsonl",
        hub::encode_workspace_dir_name(Path::new(workspace))
    )
}

#[test]
fn capture_cursor() {
    const WS: &str = "/tmp/c14-cursor-capture";
    let scenarios = vec![
        Scenario {
            name: "captures_assistant_text_and_skips_thinking",
            workspace: WS,
            files: vec![file(
                cursor_transcript(WS, "chat-1"),
                jsonl(&[
                    r#"{"role":"user","message":{"content":[{"type":"text","text":"hi"}]}}"#,
                    r#"{"type":"thinking","subtype":"delta","text":"thinking"}"#,
                    r#"{"role":"assistant","message":{"content":[{"type":"text","text":"working on C14.12"}]}}"#,
                ]),
            )],
            register: vec![reg(WS, "chat-1")],
            polls: vec![
                poll(Some("chat-1"), Some("hub-1")),
                poll(Some("chat-1"), Some("hub-1")),
            ],
        },
        Scenario {
            name: "stream_json_assistant_lines_trim_and_join_text_parts",
            workspace: WS,
            files: vec![file(
                cursor_transcript(WS, "chat-2"),
                jsonl(&[
                    r#"{"type":"system","subtype":"init","session_id":"chat-2"}"#,
                    r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"  first part  "},{"type":"tool_call","name":"read"},{"type":"text","text":"second part"}]},"session_id":"chat-2"}"#,
                    r#"{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"   "}]}}"#,
                    r#"{"role":"assistant","message":{"content":"not an array"}}"#,
                    "not json",
                ]),
            )],
            register: vec![],
            polls: vec![poll(Some("chat-2"), None)],
        },
        Scenario {
            name: "missing_transcript_is_a_noop",
            workspace: "/tmp/does-not-exist-c14",
            files: vec![],
            register: vec![reg("/tmp/does-not-exist-c14", "chat-1")],
            polls: vec![poll(Some("chat-1"), None)],
        },
        Scenario {
            name: "missing_explicit_transcript_never_falls_back_to_the_newest_chat",
            workspace: "/tmp/c14-cursor-identity-gate",
            files: vec![file(
                cursor_transcript("/tmp/c14-cursor-identity-gate", "unrelated-chat"),
                r#"{"role":"assistant","message":{"content":[{"type":"text","text":"private unrelated reply"}]}}"#,
            )],
            register: vec![],
            polls: vec![poll(Some("managed-id-with-no-transcript"), Some("hub-1"))],
        },
        Scenario {
            name: "no_session_id_picks_the_newest_chat_and_self_registers",
            workspace: WS,
            files: vec![
                file_at(
                    cursor_transcript(WS, "chat-old"),
                    r#"{"role":"assistant","message":{"content":[{"type":"text","text":"old chat"}]}}"#,
                    1_700_000_000,
                ),
                file_at(
                    cursor_transcript(WS, "chat-new"),
                    r#"{"role":"assistant","message":{"content":[{"type":"text","text":"new chat"}]}}"#,
                    1_700_000_100,
                ),
            ],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "capture_preserves_an_existing_managed_registration",
            workspace: "/tmp/c14-cursor-managed-capture",
            files: vec![file(
                cursor_transcript("/tmp/c14-cursor-managed-capture", "chat-owned-1"),
                r#"{"role":"assistant","message":{"content":[{"type":"text","text":"done"}]}}"#,
            )],
            register: vec![managed("/tmp/c14-cursor-managed-capture", "chat-owned-1")],
            polls: vec![poll(Some("chat-owned-1"), None)],
        },
    ];
    let cases = capture_cases(
        "cursor",
        scenarios,
        &|root, store, ws, disk, hub_session| {
            harness::cursor::capture_cursor_session_from(root, store, ws, disk, hub_session)
                .map(outcome_json)
        },
    );
    record("capture_cursor.json", cases);
}

// --- Gemini (Antigravity) --------------------------------------------------

fn gemini_transcript(conv_id: &str) -> String {
    format!("{conv_id}/.system_generated/logs/transcript.jsonl")
}

#[test]
fn capture_gemini() {
    const WS: &str = "/fake/workspace";
    let scenarios = vec![
        Scenario {
            name: "extracts_model_assistant_texts_from_gemini_transcript",
            workspace: WS,
            files: vec![file(
                gemini_transcript("conv-1"),
                jsonl(&[
                    r#"{"step_index":0,"source":"USER_EXPLICIT","type":"USER_INPUT","content":"hello"}"#,
                    r#"{"step_index":1,"source":"MODEL","type":"PLANNER_RESPONSE","content":"Hello! How can I assist you?"}"#,
                ]),
            )],
            register: vec![],
            polls: vec![poll(Some("conv-1"), None)],
        },
        Scenario {
            name: "picks_most_recent_gemini_session_transcript",
            workspace: WS,
            files: vec![
                file_at(
                    gemini_transcript("conv-older"),
                    jsonl(&[r#"{"source":"MODEL","content":"old"}"#]),
                    1_700_000_000,
                ),
                file_at(
                    gemini_transcript("conv-newer"),
                    jsonl(&[r#"{"source":"MODEL","content":"new"}"#]),
                    1_700_000_100,
                ),
            ],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "capture_dedups_repeated_polls_of_the_same_gemini_transcript",
            workspace: WS,
            files: vec![file(
                gemini_transcript("gemini-conv"),
                jsonl(&[
                    r#"{"source":"MODEL","type":"PLANNER_RESPONSE","content":"Antigravity task completed"}"#,
                ]),
            )],
            register: vec![],
            polls: vec![poll(None, None), poll(None, None)],
        },
        Scenario {
            name: "skips_tool_steps_tool_calls_and_tool_output_prefixes",
            workspace: WS,
            files: vec![file(
                gemini_transcript("conv-filters"),
                jsonl(&[
                    r#"{"source":"MODEL","type":"VIEW_FILE","content":"file body"}"#,
                    r#"{"source":"MODEL","type":"RUN_COMMAND","content":"ls"}"#,
                    r#"{"source":"MODEL","type":"PLANNER_RESPONSE","content":"calling a tool","tool_calls":[{"name":"x"}]}"#,
                    r#"{"source":"MODEL","type":"PLANNER_RESPONSE","content":"empty tool calls still count","tool_calls":[]}"#,
                    r#"{"source":"MODEL","content":"Created At: 2026-01-01"}"#,
                    r#"{"source":"MODEL","content":"Completed At: 2026-01-01"}"#,
                    r#"{"source":"MODEL","content":"File Path: /x"}"#,
                    r#"{"source":"MODEL","content":"<USER_REQUEST>do it</USER_REQUEST>"}"#,
                    r#"{"source":"MODEL","content":"{{ CHECKPOINT 1 }}"}"#,
                    r#"{"source":"MODEL","content":"```json\n{}\n```"}"#,
                    r#"{"source":"MODEL","content":"The following code has been modified: x"}"#,
                    r#"{"source":"SYSTEM","type":"PLANNER_RESPONSE","content":"  planner response from any source  "}"#,
                    r#"{"source":"SYSTEM","type":"NOTE","content":"not model"}"#,
                    r#"{"source":"MODEL","content":"   "}"#,
                    r#"{"source":"MODEL","content":42}"#,
                    "not json",
                ]),
            )],
            register: vec![],
            polls: vec![poll(Some("conv-filters"), Some("hub-g"))],
        },
    ];
    let cases = capture_cases(
        "gemini",
        scenarios,
        &|root, store, ws, disk, hub_session| {
            harness::gemini::capture_gemini_session_from(root, store, ws, disk, hub_session)
                .map(outcome_json)
        },
    );
    record("capture_gemini.json", cases);
}

// --- Grok ------------------------------------------------------------------

fn grok_history(workspace: &str, session: &str) -> String {
    format!(
        "{}/{session}/chat_history.jsonl",
        harness::grok::encode_workspace_dir_name(Path::new(workspace))
    )
}

#[test]
fn capture_grok() {
    const WS: &str = "/tmp/c12-grok-capture";
    let scenarios = vec![
        Scenario {
            name: "captures_assistant_text_and_skips_reasoning",
            workspace: WS,
            files: vec![file(
                grok_history(WS, "sess-1"),
                jsonl(&[
                    r#"{"type":"user","content":"hi"}"#,
                    r#"{"type":"reasoning","content":"thinking"}"#,
                    r#"{"type":"assistant","content":"working on C12"}"#,
                    r#"{"type":"tool_result","content":"ok"}"#,
                ]),
            )],
            register: vec![],
            polls: vec![poll(None, Some("hub-1")), poll(None, Some("hub-1"))],
        },
        Scenario {
            name: "missing_transcript_is_a_noop",
            workspace: "/tmp/does-not-exist-c12",
            files: vec![],
            register: vec![],
            polls: vec![poll(None, None)],
        },
        Scenario {
            name: "explicit_session_wins_and_untrimmed_text_is_kept",
            workspace: WS,
            files: vec![
                file_at(
                    grok_history(WS, "sess-old"),
                    jsonl(&[
                        r#"{"type":"assistant","content":"  old session reply  "}"#,
                        r#"{"type":"assistant","content":"   "}"#,
                    ]),
                    1_700_000_000,
                ),
                file_at(
                    grok_history(WS, "sess-new"),
                    jsonl(&[r#"{"type":"assistant","content":"new session reply"}"#]),
                    1_700_000_100,
                ),
            ],
            register: vec![],
            polls: vec![poll(Some("sess-old"), None)],
        },
    ];
    let cases = capture_cases("grok", scenarios, &|root, store, ws, disk, hub_session| {
        harness::grok::capture_grok_session_from(root, store, ws, disk, hub_session)
            .map(outcome_json)
    });
    record("capture_grok.json", cases);
}

#[test]
fn workspace_dir_names() {
    let workspaces = [
        "/work/user/Repositories/Repo/Coding-Assistants",
        "/tmp/with space/and.dots_and-dash",
        "/tmp/unicode-é",
    ];
    let cases = workspaces
        .iter()
        .map(|ws| {
            let path = Path::new(ws);
            json!({
                "name": ws,
                "input": ws,
                "output": {
                    "claude": harness::claude::encode_workspace_dir_name(path),
                    "cursor": hub::encode_workspace_dir_name(path),
                    "grok": harness::grok::encode_workspace_dir_name(path),
                    "qwen": hub::encode_qwen_workspace_dir_name(path),
                },
            })
        })
        .collect();
    record("workspace_dir_names.json", cases);
}

// --- Hermes ----------------------------------------------------------------

const HERMES_SESSION: &str = "20260912_232548_916eae";
const HERMES_EXPORT: &str = r#"{"id":"20260912_232548_916eae","cwd":"/tmp/ws","messages":[{"id":"3","role":"user","content":"Reply with the single word: pong","reasoning":"None"},{"id":"4","role":"assistant","content":"pong","reasoning":"The user wants pong.","finish_reason":"stop"},{"id":"5","role":"assistant","content":"   ","reasoning":"None"},{"id":"6","role":"tool","content":"tool output","reasoning":"None"}]}
{"id":"20260911_000000_aaaaaa","cwd":"/other","messages":[{"id":"7","role":"assistant","content":"other session text","reasoning":"r"}]}"#;
const HERMES_SAMPLE: &str = r#"{"estimated_cost_usd":0.0,"cost_status":"estimated","input_tokens":12356,"output_tokens":17,"cache_read_tokens":0,"cache_write_tokens":0,"reasoning_tokens":13,"total_tokens":12373,"api_calls":1,"model":"upstage/solar-pro4:free","provider":"nous","session_id":"20260912_232548_916eae","completed":true,"failed":false}"#;

#[test]
fn hermes_export_texts() {
    let cases: Vec<(&str, &str, usize)> = vec![
        ("assistant_texts_skip_reasoning_tool_and_blank", HERMES_EXPORT, 100),
        ("assistant_texts_honor_the_tail_window", HERMES_EXPORT, 1),
        ("malformed_lines_and_missing_messages_are_skipped", "not json\n{\"id\":\"x\"}\n\n{\"messages\":[{\"role\":\"assistant\",\"content\":[\"not a string\"]},{\"role\":\"assistant\",\"content\":\"kept\"}]}", 200),
    ];
    let out = cases
        .into_iter()
        .map(|(name, export, tail)| {
            json!({
                "name": name,
                "input": {"export": export, "tail_messages": tail},
                "output": harness::hermes::assistant_texts_from_export(export, tail),
            })
        })
        .collect();
    record("hermes_export_texts.json", out);
}

/// Hermes capture: `export.jsonl` under the scratch root is the export CLI's stdout
/// (absent = the export failed with "hermes sessions export failed"); `usage/` is the
/// `--usage-file` directory. The disk session id is the Hermes session id.
#[test]
fn capture_hermes() {
    const WS: &str = "/tmp/ws";
    let scenarios = vec![
        Scenario {
            name: "capture_records_and_deduplicates",
            workspace: WS,
            files: vec![file("export.jsonl", HERMES_EXPORT)],
            register: vec![],
            polls: vec![
                poll(Some(HERMES_SESSION), None),
                poll(Some(HERMES_SESSION), None),
            ],
        },
        Scenario {
            name: "export_failure_still_records_usage_then_returns_the_error",
            workspace: WS,
            files: vec![file_at(
                format!("usage/{HERMES_SESSION}.json"),
                r#"{"input_tokens":3,"output_tokens":4,"provider":"nous","session_id":"20260912_232548_916eae","estimated_cost_usd":1.5}"#,
                1_700_000_000,
            )],
            register: vec![],
            polls: vec![poll(Some(HERMES_SESSION), Some("hub-hermes"))],
        },
        Scenario {
            name: "export_failure_with_no_usage_directory_records_nothing",
            workspace: WS,
            files: vec![],
            register: vec![],
            polls: vec![poll(Some(HERMES_SESSION), None)],
        },
        Scenario {
            name: "export_success_records_usage_before_capture",
            workspace: WS,
            files: vec![
                file("export.jsonl", HERMES_EXPORT),
                file_at(
                    format!("usage/{HERMES_SESSION}.json"),
                    r#"{"input_tokens":8,"output_tokens":1,"provider":"nous","session_id":"20260912_232548_916eae"}"#,
                    1_700_000_000,
                ),
            ],
            register: vec![],
            polls: vec![
                poll(Some(HERMES_SESSION), None),
                poll(Some(HERMES_SESSION), None),
            ],
        },
        Scenario {
            name: "replacing_the_usage_file_adds_a_row_and_keeps_the_old_one",
            workspace: WS,
            files: vec![
                file("export.jsonl", HERMES_EXPORT),
                file_at(
                    format!("usage/{HERMES_SESSION}.json"),
                    HERMES_SAMPLE,
                    1_700_000_000,
                ),
            ],
            register: vec![],
            polls: vec![
                poll(Some(HERMES_SESSION), None),
                poll_after(
                    vec![file_at(
                        format!("usage/{HERMES_SESSION}.json"),
                        r#"{"input_tokens":50,"output_tokens":2,"reasoning_tokens":3,"cache_read_tokens":1,"cache_write_tokens":1,"model":"upstage/solar-pro4:free","provider":"nous","session_id":"20260912_232548_916eae","completed":true,"failed":false,"estimated_cost_usd":1.25}"#,
                        1_700_000_001,
                    )],
                    Some(HERMES_SESSION),
                    None,
                ),
            ],
        },
    ];
    let cases = capture_cases(
        "hermes",
        scenarios,
        &|root, store, ws, disk, hub_session| {
            let export = fs::read_to_string(root.join("export.jsonl"))
                .map_err(|_| "hermes sessions export failed".to_string());
            harness::hermes::capture_with_export(
                store,
                ws,
                disk.unwrap(),
                hub_session,
                &root.join("usage"),
                export,
            )
            .map(outcome_json)
        },
    );
    record("capture_hermes.json", cases);
}

/// Hermes `--usage-file` reports: each case is a usage directory (or one file) and the
/// session filter; output is every report kept, with its usage key
/// (`<session>:<stem>:<mtime nanos>:<fnv1a64 of bytes>`).
#[test]
fn spend_hermes() {
    let cases: Vec<(&str, Vec<InFile>, Option<&str>, Option<&str>)> = vec![
        (
            "documented_sample_records_tokens_model_and_gateway_not_cost",
            vec![file_at(
                format!("{HERMES_SESSION}.json"),
                HERMES_SAMPLE,
                1_700_000_000,
            )],
            None,
            Some(HERMES_SESSION),
        ),
        (
            "missing_input_stays_absent_and_a_file_with_no_token_keys_writes_nothing",
            vec![
                file_at(
                    format!("{HERMES_SESSION}.json"),
                    r#"{"output_tokens":4,"reasoning_tokens":1,"cache_write_tokens":2,"session_id":"20260912_232548_916eae","provider":"nous"}"#,
                    1_700_000_000,
                ),
                file_at(
                    "no-tokens.json",
                    r#"{"estimated_cost_usd":9.5,"api_calls":1,"total_tokens":10,"model":"m","provider":"nous","session_id":"20260912_232548_916eae"}"#,
                    1_700_000_000,
                ),
            ],
            None,
            Some(HERMES_SESSION),
        ),
        (
            "failed_report_still_records_tokens_and_estimated_dollars_are_not_cost",
            vec![file_at(
                "oneshot-failed.json",
                r#"{"estimated_cost_usd":4.25,"cost_status":"estimated","input_tokens":3,"output_tokens":4,"reasoning_tokens":5,"failed":true,"completed":false,"model":"m","provider":"nous","session_id":"20260912_232548_916eae"}"#,
                1_700_000_000,
            )],
            None,
            Some(HERMES_SESSION),
        ),
        (
            "another_sessions_report_is_not_recorded_for_this_session",
            vec![
                file_at(
                    "other-session.json",
                    r#"{"input_tokens":99,"provider":"nous","session_id":"other-session"}"#,
                    1_700_000_000,
                ),
                file_at(
                    "oneshot-1.json",
                    r#"{"input_tokens":7,"provider":"nous","session_id":"20260912_232548_916eae"}"#,
                    1_700_000_000,
                ),
                file_at(
                    format!("{HERMES_SESSION}.json"),
                    r#"{"input_tokens":8,"provider":"nous","session_id":"not-this"}"#,
                    1_700_000_000,
                ),
                file_at("notes.txt", "ignored: not a .json file", 1_700_000_000),
            ],
            None,
            Some(HERMES_SESSION),
        ),
        (
            "managed_prefix_matches_the_disk_session_id",
            vec![file_at(
                "oneshot-2.json",
                r#"{"input_tokens":5,"provider":"hermes","session_id":"20260912_232548_916eae"}"#,
                1_700_000_000,
            )],
            None,
            Some("managed-20260912_232548_916eae"),
        ),
        (
            "invalid_numbers_stay_absent_without_adding_reasoning_to_output",
            vec![file_at(
                "edge.json",
                r#"{"input_tokens":-1,"output_tokens":4294967295,"reasoning_tokens":1,"cache_read_tokens":1.5,"cache_write_tokens":0,"provider":"hermes","session_id":"s"}"#,
                1_700_000_000,
            )],
            Some("edge.json"),
            None,
        ),
        (
            "non_object_json_and_unfiltered_directory",
            vec![
                file_at("array.json", "[1,2,3]", 1_700_000_000),
                file_at("bad.json", "{not json", 1_700_000_000),
                file_at(
                    "good.json",
                    r#"{"input_tokens":1,"cache_read_tokens":4294967295,"cache_write_tokens":1}"#,
                    1_700_000_000,
                ),
            ],
            None,
            None,
        ),
    ];
    let mut out = Vec::new();
    for (name, files, single, session) in cases {
        let tmp = tempfile::tempdir().unwrap();
        write_files(tmp.path(), &files);
        let target = match single {
            Some(one) => tmp.path().join(one),
            None => tmp.path().to_path_buf(),
        };
        let turns = harness::hermes_spend::hermes_usage_turns(&target, session);
        out.push(json!({
            "name": name,
            "input": {"files": files_json(&files), "path": single.unwrap_or("."), "session_id": session},
            "output": turns.iter().map(|t| {
                let mut v = turn_json(&t.turn);
                v["via_gateway"] = json!(t.via_gateway);
                v
            }).collect::<Vec<_>>(),
        }));
    }
    record("spend_hermes.json", out);
}

// --- Kimi ------------------------------------------------------------------

const KIMI_LIVE: &str = r#"{"type":"usage.record","agentId":"main","model":"kimi-code/kimi-for-coding","usage":{"inputOther":1849,"output":21,"inputCacheRead":18944,"inputCacheCreation":0},"usageScope":"turn","time":1789127115599}"#;
const KIMI_TEXT: &str = r#"{"type":"context.append_loop_event","agentId":"main","event":{"type":"content.part","part":{"type":"text","text":"Captured text from Kimi"}},"time":200}"#;

fn kimi_session(session: &str, cwd: &str, agent: &str, body: &str) -> Vec<InFile> {
    vec![
        file(
            format!("wd_test_123/{session}/state.json"),
            format!(r#"{{"id":"{session}","cwd":"{cwd}"}}"#),
        ),
        file(
            format!("wd_test_123/{session}/agents/{agent}/wire.jsonl"),
            body,
        ),
    ]
}

fn kimi_wire(session: &str, agent: &str, body: &str) -> InFile {
    file(
        format!("wd_test_123/{session}/agents/{agent}/wire.jsonl"),
        body,
    )
}

#[test]
fn capture_kimi() {
    const WS: &str = "/test/workspace";
    let swarm_session = "session_abc-123";
    let mut swarm_files = kimi_session(
        swarm_session,
        WS,
        "main",
        concat!(
            "{\"type\":\"context.append_loop_event\",\"agentId\":\"main\",\"event\":{\"type\":\"content.part\",\"part\":{\"type\":\"text\",\"text\":\"main summary\"}},\"time\":1}\n",
            "{\"type\":\"context.append_loop_event\",\"agentId\":\"coder\",\"event\":{\"type\":\"content.part\",\"part\":{\"type\":\"text\",\"text\":\"coder multiplexed into main wire\"}},\"time\":2}\n",
            "{\"type\":\"swarm.unknown_future_event\",\"agentId\":\"plan\",\"payload\":{}}\n",
        ),
    );
    swarm_files.push(kimi_wire(
        swarm_session,
        "coder",
        "{\"type\":\"context.append_loop_event\",\"event\":{\"type\":\"content.part\",\"part\":{\"type\":\"text\",\"text\":\"coder own wire\"}},\"time\":3}\n",
    ));
    swarm_files.push(kimi_wire(
        swarm_session,
        "explore",
        "{\"type\":\"context.append_message\",\"message\":{\"role\":\"assistant\",\"content\":\"explore own wire\"},\"time\":4}\n",
    ));

    let later = r#"{"type":"usage.record","usage":{"inputOther":3,"output":4,"inputCacheRead":1,"inputCacheCreation":1},"usageScope":"turn","time":1789127115600}"#;
    let scenarios = vec![
        Scenario {
            name: "capture_records_swarm_subagents_with_attribution_and_dedups",
            workspace: WS,
            files: swarm_files,
            register: vec![],
            polls: vec![
                poll(Some(swarm_session), None),
                poll(Some(swarm_session), None),
            ],
        },
        Scenario {
            name: "extracts_text_and_skips_think_injected_and_unknown_events",
            workspace: WS,
            files: kimi_session(
                "session_skip_rules",
                WS,
                "main",
                r#"{"type":"permission.set_mode","agentId":"main","mode":"auto","time":100}
{"type":"turn.prompt","agentId":"main","input":[{"type":"text","text":"user prompt"}],"origin":{"kind":"user"},"time":101}
{"type":"context.append_message","agentId":"main","message":{"role":"user","content":[{"type":"text","text":"user prompt"}]},"time":102}
{"type":"context.append_message","agentId":"main","message":{"role":"assistant","content":"system injection prompt","origin":{"kind":"injected"}},"time":103}
{"type":"context.append_loop_event","agentId":"main","event":{"type":"content.part","part":{"type":"think","think":"Internal reasoning to ignore"}},"time":104}
{"type":"context.append_loop_event","agentId":"main","event":{"type":"content.part","part":{"type":"text","text":"First assistant response"}},"time":105}
{"type":"swarm.dispatch","agentId":"main","workers":["coder","explore"],"time":106}
{"type":"subagent.spawn","agentId":"coder","task":"scan","time":107}
not json at all
{"type":"context.append_loop_event","agentId":"main","event":{"type":"content.part","part":{"type":"text","text":"Second assistant turn"}},"time":108}
{"type":"context.append_message","message":{"role":"assistant","content":[{"type":"text","text":"no agentId, falls back to wire agent"},{"type":"text","text":"second block"}]},"time":109}
"#,
            ),
            register: vec![],
            polls: vec![poll(Some("session_skip_rules"), Some("hub-kimi"))],
        },
        Scenario {
            name: "turn_record_writes_tokens_and_model_and_repoll_does_not",
            workspace: WS,
            files: kimi_session(
                "session_live",
                "/tmp/ws",
                "main",
                &format!("{KIMI_TEXT}\n{KIMI_LIVE}\n"),
            ),
            register: vec![],
            polls: vec![
                poll(Some("session_live"), Some("hub-kimi")),
                poll(Some("session_live"), Some("hub-kimi")),
            ],
        },
        Scenario {
            name: "a_later_time_adds_a_second_row",
            workspace: WS,
            files: kimi_session(
                "session_twice",
                "/tmp/ws",
                "main",
                &format!("{KIMI_LIVE}\n"),
            ),
            register: vec![],
            polls: vec![
                poll(Some("session_twice"), None),
                poll_after(
                    vec![kimi_wire(
                        "session_twice",
                        "main",
                        &format!("{KIMI_LIVE}\n{later}\n"),
                    )],
                    Some("session_twice"),
                    None,
                ),
            ],
        },
        Scenario {
            name: "same_time_with_different_bytes_records_twice",
            workspace: WS,
            files: kimi_session(
                "session_same_time",
                "/tmp/ws",
                "main",
                &jsonl(&[
                    r#"{"type":"usage.record","usage":{"output":1},"usageScope":"turn","time":10}"#,
                    r#"{"type":"usage.record","usage":{"output":2},"usageScope":"turn","time":10}"#,
                ]),
            ),
            register: vec![],
            polls: vec![poll(Some("session_same_time"), None)],
        },
        Scenario {
            name: "foreign_scope_non_usage_and_empty_usage_write_nothing",
            workspace: WS,
            files: kimi_session(
                "session_skip",
                "/tmp/ws",
                "main",
                &jsonl(&[
                    r#"{"type":"usage.record","usage":{"inputOther":9,"output":8},"usageScope":"session","time":1}"#,
                    KIMI_TEXT,
                    r#"{"type":"usage.record","time":2}"#,
                    r#"{"type":"usage.record","usage":{},"usageScope":"turn","time":3}"#,
                ]),
            ),
            register: vec![],
            polls: vec![poll(Some("session_skip"), None)],
        },
        Scenario {
            name: "missing_scope_still_records",
            workspace: WS,
            files: kimi_session(
                "session_noscope",
                "/tmp/ws",
                "main",
                &jsonl(&[
                    r#"{"type":"usage.record","model":"kimi-code/kimi-for-coding","usage":{"inputOther":4,"output":5,"inputCacheCreation":6},"time":99}"#,
                ]),
            ),
            register: vec![],
            polls: vec![poll(Some("session_noscope"), None)],
        },
        Scenario {
            name: "missing_token_key_stays_absent_and_tool_only_still_records",
            workspace: WS,
            files: kimi_session(
                "session_partial",
                "/tmp/ws",
                "main",
                &jsonl(&[
                    r#"{"type":"tool.call","name":"Read"}"#,
                    r#"{"type":"usage.record","usage":{"output":7,"inputCacheRead":3},"usageScope":"turn","time":5}"#,
                    r#"{"type":"usage.record","usage":{"inputOther":0},"usageScope":"turn","time":6}"#,
                ]),
            ),
            register: vec![],
            polls: vec![poll(Some("session_partial"), None)],
        },
        Scenario {
            name: "invalid_counters_leave_that_field_absent",
            workspace: WS,
            files: kimi_session(
                "session_invalid",
                "/tmp/ws",
                "main",
                &jsonl(&[
                    r#"{"type":"usage.record","usage":{"inputOther":-1,"output":1.5,"inputCacheRead":4294967296,"inputCacheCreation":2},"usageScope":"turn","time":1}"#,
                    r#"{"type":"usage.record","usage":{"inputCacheRead":4294967295,"inputCacheCreation":1,"output":3},"usageScope":"turn","time":2}"#,
                ]),
            ),
            register: vec![],
            polls: vec![poll(Some("session_invalid"), None)],
        },
        Scenario {
            name: "managed_and_disk_aliases_share_one_usage_identity",
            workspace: WS,
            files: kimi_session(
                "session_alias",
                "/tmp/ws",
                "main",
                &format!("{KIMI_LIVE}\n"),
            ),
            register: vec![],
            polls: vec![
                poll(Some("session_alias"), Some("hub-alias")),
                poll(Some("managed-session_alias"), Some("hub-alias")),
                poll(Some("alias"), Some("hub-alias")),
            ],
        },
        Scenario {
            name: "unknown_session_is_not_found",
            workspace: WS,
            files: kimi_session("session_present", WS, "main", &format!("{KIMI_TEXT}\n")),
            register: vec![],
            polls: vec![
                poll(Some("session_absent"), None),
                poll(Some("pending"), None),
            ],
        },
    ];
    let cases = capture_cases("kimi", scenarios, &|root, store, ws, disk, hub_session| {
        harness::kimi::capture_kimi_session_from(root, store, ws, disk, hub_session)
            .map(outcome_json)
    });
    record("capture_kimi.json", cases);
}

#[test]
fn kimi_wire_helpers() {
    let agents = [
        "main",
        "coder",
        "Explore Worker 2",
        "///",
        "UPPER_case-ok",
        "",
    ];
    let agent_ids: Vec<Value> = agents
        .iter()
        .map(|a| json!({"input": a, "output": hub::kimi_capture_agent_id(a)}))
        .collect();

    // Wire-log enumeration: paths are reported relative to the session directory.
    let tmp = tempfile::tempdir().unwrap();
    let layouts: Vec<(&str, Vec<InFile>, &str)> = vec![
        (
            "wire_logs_enumerates_main_then_sorted_subagent_siblings",
            vec![
                file("agents/main/wire.jsonl", "{}\n"),
                file("agents/explore/wire.jsonl", "{}\n"),
                file("agents/coder/wire.jsonl", "{}\n"),
                file("agents/empty/notes.txt", "no wire here"),
            ],
            "agents/main/wire.jsonl",
        ),
        (
            "legacy_single_wire_layout_yields_main_only",
            vec![file("wire.jsonl", "{}\n")],
            "wire.jsonl",
        ),
    ];
    let mut enumerations = Vec::new();
    for (name, files, main) in layouts {
        let dir = tmp.path().join(name);
        write_files(&dir, &files);
        let logs = hub::kimi_session_wire_logs(&dir.join(main));
        let logs: Vec<Value> = logs
            .into_iter()
            .map(|(agent, path)| json!([agent, path.strip_prefix(&dir).unwrap().to_string_lossy()]))
            .collect();
        enumerations.push(json!({
            "name": name,
            "input": {"files": files_json(&files), "main_wire": main},
            "output": logs,
        }));
    }

    // Raw text extraction with tail windows and the multiplexed agentId override.
    let multiplexed = r#"{"type":"context.append_loop_event","agentId":"main","event":{"type":"content.part","part":{"type":"text","text":"main says"}},"time":1}
{"type":"context.append_loop_event","agentId":"coder","event":{"type":"content.part","part":{"type":"text","text":"coder says"}},"time":2}
{"type":"context.append_message","message":{"role":"assistant","content":[{"type":"text","text":"no agentId, falls back to wire agent"}]},"time":3}
{"type":"context.append_message","agentId":"  ","message":{"role":"assistant","content":"blank agentId falls back too"},"time":4}
"#;
    let path = tmp.path().join("multiplexed.jsonl");
    fs::write(&path, multiplexed).unwrap();
    let texts: Vec<Value> = [(100usize, "main"), (2, "worker")]
        .iter()
        .map(|(tail, agent)| {
            let got = hub::recent_kimi_wire_texts(&path, *tail, agent);
            json!({
                "name": format!("tail_{tail}_wire_agent_{agent}"),
                "input": {"content": multiplexed, "tail_lines": tail, "wire_agent": agent},
                "output": got.iter().map(|c| json!({"agent": c.agent, "text": c.text})).collect::<Vec<_>>(),
            })
        })
        .collect();

    record(
        "kimi_wire_helpers.json",
        vec![
            json!({"name": "kimi_capture_agent_id", "input": agents, "output": agent_ids}),
            json!({"name": "kimi_session_wire_logs", "input": null, "output": enumerations}),
            json!({"name": "recent_kimi_wire_texts", "input": null, "output": texts}),
        ],
    );
}

#[test]
fn spend_kimi() {
    let raw = r#"{"type":"usage.record","usage":{"output":1},"usageScope":"turn","time":10}"#;
    let no_time = r#"{"type":"usage.record","usage":{"output":2},"usageScope":"turn"}"#;
    let older = r#"{"type":"usage.record","usage":{"output":9},"usageScope":"turn","time":1}"#;
    let float_time = r#"{"type":"usage.record","usage":{"output":3},"time":12.5}"#;
    let neg_time = r#"{"type":"usage.record","usage":{"output":4},"time":-7}"#;
    let cases: Vec<(&str, &str, String, usize, Option<&str>)> = vec![
        (
            "usage_key_joins_session_time_and_raw_line_hash",
            "session_from_dir/agents/main/wire.jsonl",
            jsonl(&[raw]),
            2000,
            Some("capture-sess"),
        ),
        (
            "no_time_key_is_session_plus_line_hash",
            "session_from_dir/agents/main/wire.jsonl",
            jsonl(&[no_time]),
            2000,
            None,
        ),
        (
            "blank_capture_id_still_uses_the_directory",
            "session_from_dir/agents/main/wire.jsonl",
            jsonl(&[no_time]),
            2000,
            Some("  "),
        ),
        (
            "tail_window_keeps_only_the_last_line",
            "session_from_dir/agents/main/wire.jsonl",
            jsonl(&[older, no_time]),
            1,
            Some("s"),
        ),
        (
            "float_and_negative_times",
            "session_from_dir/agents/main/wire.jsonl",
            jsonl(&[float_time, neg_time]),
            2000,
            None,
        ),
        (
            "legacy_wire_in_the_session_directory",
            "session_legacy/wire.jsonl",
            jsonl(&[raw]),
            2000,
            None,
        ),
        (
            "live_record",
            "wd_x/session_live/agents/main/wire.jsonl",
            jsonl(&[KIMI_TEXT, KIMI_LIVE]),
            2000,
            Some("session_live"),
        ),
    ];
    let mut out = Vec::new();
    for (name, rel, body, tail, capture_id) in cases {
        let tmp = tempfile::tempdir().unwrap();
        let path = tmp.path().join(rel);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(&path, &body).unwrap();
        let turns = harness::kimi_spend::kimi_measured_turns(&path, tail, capture_id);
        out.push(json!({
            "name": name,
            "input": {"path": rel, "content": body, "tail_lines": tail, "capture_session_id": capture_id},
            "output": turns.iter().map(turn_json).collect::<Vec<_>>(),
        }));
    }
    record("spend_kimi.json", out);
}

// --- Muse ------------------------------------------------------------------

const MUSE_UUID: &str = "123e4567-e89b-42d3-a456-426614174000";

fn muse_log(dir: &str) -> InFile {
    file(
        format!("{dir}/session.jsonl"),
        jsonl(&[
            r#"{"payload_type":"runtime.session.metadata","payload":{"kind":"metadata","record":{"workspace_root":"/tmp/c14-muse-capture"}}}"#,
            r#"{"payload_type":"runtime.user_intent.accepted","payload":{"refill_blocks":[{"kind":"text","text":"do the thing"}]}}"#,
            r#"{"payload_type":"runtime.session","payload":{"kind":"run","event":{"kind":"assistant_message_committed","text":"working on C14.11"}}}"#,
            r#"{"payload_type":"runtime.session","payload":{"kind":"run","event":{"kind":"started","prompt":"do the thing"}}}"#,
            r#"{"payload_type":"runtime.session","payload":{"kind":"run","event":{"kind":"assistant_message_committed","text":"   "}}}"#,
            r#"{"payload_type":"runtime.session","payload":{"kind":"run"}}"#,
        ]),
    )
}

#[test]
fn capture_muse() {
    const WS: &str = "/tmp/c14-muse-capture";
    let managed_id = format!("managed-{MUSE_UUID}");
    let scenarios = vec![
        Scenario {
            name: "captures_committed_assistant_text_and_skips_plumbing",
            workspace: WS,
            files: vec![muse_log(&format!("2026/09/08/{MUSE_UUID}"))],
            register: vec![reg(WS, MUSE_UUID)],
            polls: vec![
                poll(Some(MUSE_UUID), Some("hub-1")),
                poll(Some(MUSE_UUID), Some("hub-1")),
            ],
        },
        Scenario {
            name: "managed_hub_id_resolves_to_the_stripped_uuid_log",
            workspace: WS,
            files: vec![muse_log(MUSE_UUID)],
            register: vec![managed(WS, &managed_id)],
            polls: vec![poll(Some(&managed_id), None)],
        },
        Scenario {
            name: "unregistered_workspace_self_registers_the_log_directory",
            workspace: WS,
            files: vec![muse_log(&format!("2026/09/08/{MUSE_UUID}"))],
            register: vec![],
            polls: vec![poll(Some(MUSE_UUID), None)],
        },
        Scenario {
            name: "missing_transcript_is_a_noop",
            workspace: "/tmp/does-not-exist-c14",
            files: vec![],
            register: vec![],
            polls: vec![poll(Some(MUSE_UUID), None), poll(None, None)],
        },
    ];
    let cases = capture_cases("muse", scenarios, &|root, store, ws, disk, hub_session| {
        harness::muse::capture_muse_session_from(root, store, ws, disk, hub_session)
            .map(outcome_json)
    });
    record("capture_muse.json", cases);
}

// --- Qwen ------------------------------------------------------------------

const QWEN_UUID: &str = "7acdda1c-9a68-4d08-8ca0-6f2bce8327b7";
const QWEN_SAMPLE: &str = concat!(
    r#"{"version":1,"sessionId":"S","timestamp":1788978939883,"#,
    r#""startTime":1788978936079,"project":"/tmp/qwen","models":{"qwen3.5-plus":{"#,
    r#""requests":1,"inputTokens":12,"outputTokens":4,"cachedTokens":2,"thoughtsTokens":3,"#,
    r#""totalTokens":19,"totalLatencyMs":3257}},"tools":{"totalCalls":0,"totalSuccess":0,"#,
    r#""totalFail":0,"byName":{}}}"#,
    "\n",
);

fn qwen_chat(workspace: &str) -> InFile {
    let lines = [
        format!(
            r#"{{"uuid":"a","sessionId":"{QWEN_UUID}","type":"system","provenance":"system","cwd":"{workspace}","message":{{"role":"system","parts":[{{"text":"boot"}}]}}}}"#
        ),
        format!(
            r#"{{"uuid":"b","sessionId":"{QWEN_UUID}","type":"user","provenance":"real_user","cwd":"{workspace}","message":{{"role":"user","parts":[{{"text":"say hi"}}]}}}}"#
        ),
        format!(
            r#"{{"uuid":"c","sessionId":"{QWEN_UUID}","type":"assistant","provenance":"system","cwd":"{workspace}","message":{{"role":"assistant","parts":[{{"text":"Hello from Qwen"}}]}}}}"#
        ),
        format!(
            r#"{{"uuid":"d","sessionId":"{QWEN_UUID}","type":"assistant","provenance":"system","cwd":"{workspace}","message":{{"role":"assistant","parts":[{{"text":""}}]}}}}"#
        ),
        format!(
            r#"{{"uuid":"e","sessionId":"{QWEN_UUID}","type":"assistant","cwd":"{workspace}","message":{{"role":"assistant","parts":[{{"text":"part one"}},{{"thought":true}},{{"text":"  "}},{{"text":"part two"}}]}}}}"#
        ),
    ];
    let refs: Vec<&str> = lines.iter().map(String::as_str).collect();
    file(
        format!(
            "projects/{}/chats/{QWEN_UUID}.jsonl",
            hub::encode_qwen_workspace_dir_name(Path::new(workspace))
        ),
        jsonl(&refs),
    )
}

/// Qwen capture: chats live under `projects/` in the scratch root and the
/// end-of-session totals file is `usage_record.jsonl` beside it.
#[test]
fn capture_qwen() {
    const WS: &str = "/tmp/c14-qwen-capture";
    let managed_id = format!("managed-{QWEN_UUID}");
    let usage_line = format!(
        r#"{{"sessionId":"{QWEN_UUID}","models":{{"m":{{"inputTokens":12,"outputTokens":3}}}}}}"#
    );
    let scenarios = vec![
        Scenario {
            name: "captures_assistant_text_and_skips_system_and_user",
            workspace: WS,
            files: vec![qwen_chat(WS)],
            register: vec![reg(WS, QWEN_UUID)],
            polls: vec![
                poll(Some(QWEN_UUID), Some("hub-1")),
                poll(Some(QWEN_UUID), Some("hub-1")),
            ],
        },
        Scenario {
            name: "managed_hub_id_resolves_to_the_stripped_uuid_log",
            workspace: WS,
            files: vec![
                qwen_chat(WS),
                file("usage_record.jsonl", jsonl(&[&usage_line])),
            ],
            register: vec![managed(WS, &managed_id)],
            polls: vec![poll(Some(&managed_id), Some("hub-m"))],
        },
        Scenario {
            name: "missing_transcript_is_a_noop",
            workspace: "/tmp/does-not-exist-c14-qwen",
            files: vec![],
            register: vec![],
            polls: vec![poll(Some(QWEN_UUID), None), poll(None, None)],
        },
        Scenario {
            name: "measured_usage_is_recorded_even_when_the_chat_log_is_unavailable",
            workspace: WS,
            files: vec![file("usage_record.jsonl", jsonl(&[&usage_line]))],
            register: vec![],
            polls: vec![
                poll(Some(QWEN_UUID), Some("hub-s")),
                poll(Some(QWEN_UUID), Some("hub-s")),
            ],
        },
    ];
    let cases = capture_cases("qwen", scenarios, &|root, store, ws, disk, hub_session| {
        harness::qwen::capture_with_usage(
            &root.join("projects"),
            store,
            ws,
            disk,
            hub_session,
            &root.join("usage_record.jsonl"),
        )
        .map(outcome_json)
    });
    record("capture_qwen.json", cases);
}

#[test]
fn spend_qwen() {
    let cases: Vec<(&str, String, &str)> = vec![
        ("sample_line_records_tokens", QWEN_SAMPLE.to_string(), "S"),
        (
            "later_line_records_only_the_increase",
            format!(
                "{QWEN_SAMPLE}{}",
                concat!(
                    r#"{"version":1,"sessionId":"S","timestamp":1788978940000,"#,
                    r#""models":{"qwen3.5-plus":{"inputTokens":20,"outputTokens":6,"#,
                    r#""cachedTokens":2,"thoughtsTokens":5,"totalTokens":99}}}"#,
                    "\n",
                )
            ),
            "S",
        ),
        (
            "equal_totals_add_nothing",
            format!(
                "{QWEN_SAMPLE}{}",
                concat!(
                    r#"{"version":1,"sessionId":"S","timestamp":1788978940001,"#,
                    r#""models":{"qwen3.5-plus":{"inputTokens":12,"outputTokens":4,"#,
                    r#""cachedTokens":2,"thoughtsTokens":3}}}"#,
                    "\n",
                )
            ),
            "S",
        ),
        (
            "counter_reset_records_the_new_value",
            jsonl(&[
                r#"{"sessionId":"S","models":{"m":{"inputTokens":12,"outputTokens":9,"cachedTokens":4}}}"#,
                r#"{"sessionId":"S","timestamp":2,"models":{"m":{"inputTokens":3,"outputTokens":1,"cachedTokens":1}}}"#,
            ]),
            "S",
        ),
        (
            "other_session_ids_are_not_attributed_to_this_capture",
            format!(
                "{}\n{QWEN_SAMPLE}",
                r#"{"sessionId":"OTHER","models":{"m":{"inputTokens":1000,"outputTokens":1000}}}"#
            ),
            "S",
        ),
        (
            "no_models_writes_nothing",
            "{\"sessionId\":\"S\",\"timestamp\":1}\n".to_string(),
            "S",
        ),
        (
            "missing_input_leaves_prompt_absent",
            jsonl(&[
                r#"{"sessionId":"S","models":{"qwen3.5-plus":{"outputTokens":4,"thoughtsTokens":3}}}"#,
            ]),
            "S",
        ),
        (
            "two_model_keys_sum_and_the_label_is_sorted",
            jsonl(&[concat!(
                r#"{"sessionId":"S","models":{"#,
                r#""qwen3.5-plus":{"inputTokens":10,"outputTokens":1},"#,
                r#""qwen-max":{"inputTokens":2,"outputTokens":3,"cachedTokens":4}}}"#,
            )]),
            "S",
        ),
        (
            "missing_bucket_does_not_erase_its_previous_total",
            jsonl(&[
                r#"{"sessionId":"S","timestamp":1,"models":{"m":{"inputTokens":12,"outputTokens":4}}}"#,
                r#"{"sessionId":"S","timestamp":2,"models":{"m":{"outputTokens":5}}}"#,
                r#"{"sessionId":"S","timestamp":3,"models":{"m":{"inputTokens":12,"outputTokens":6}}}"#,
            ]),
            "S",
        ),
        (
            "invalid_counters_are_left_out_of_the_sum_and_blank_session_matches_nothing",
            jsonl(&[
                r#"{"sessionId":" S ","models":{"a":{"inputTokens":-1,"outputTokens":1.5,"cachedTokens":4294967296},"b":{"inputTokens":4294967295,"outputTokens":7}," ":{"inputTokens":1}}}"#,
                "not json",
            ]),
            "S",
        ),
        (
            "blank_session_id_reads_nothing",
            QWEN_SAMPLE.to_string(),
            "  ",
        ),
    ];
    let mut out = Vec::new();
    for (name, body, session) in cases {
        let tmp = tempfile::tempdir().unwrap();
        let path = tmp.path().join("usage_record.jsonl");
        fs::write(&path, &body).unwrap();
        let turns = harness::qwen_spend::session_turns(&path, session);
        out.push(json!({
            "name": name,
            "input": {"content": body, "session_id": session},
            "output": turns.iter().map(turn_json).collect::<Vec<_>>(),
        }));
    }
    record("spend_qwen.json", out);
}

// --- Vibe ------------------------------------------------------------------

const VIBE_UUID: &str = "123e4567-e89b-42d3-a456-426614174000";
const VIBE_DIR: &str = "session_20260909_120000_abc";
const VIBE_SAMPLE_STATS: &str = r#"{
    "steps": 2,
    "session_prompt_tokens": 4967,
    "session_completion_tokens": 40,
    "session_cached_tokens": 2048,
    "context_tokens": 5007,
    "tool_calls_agreed": 0,
    "tool_calls_rejected": 0,
    "tool_calls_hook_denied": 0,
    "tool_calls_failed": 0,
    "tool_calls_succeeded": 0,
    "last_turn_prompt_tokens": 4967,
    "last_turn_completion_tokens": 40
}"#;

fn vibe_messages(dir: &str) -> InFile {
    file(
        format!("{dir}/messages.jsonl"),
        jsonl(&[
            r#"{"role":"user","content":"do the thing"}"#,
            r#"{"role":"assistant","content":"working on S7 capture"}"#,
            r#"{"role":"assistant","reasoning_content":"thinking..."}"#,
            r#"{"role":"assistant","injected":true,"content":"/goal [GOAL] do the thing"}"#,
            r#"{"role":"tool","content":"tool output"}"#,
            r#"{"role":"assistant","injected":false,"content":"  explicit injected false is kept  "}"#,
        ]),
    )
}

fn vibe_meta(dir: &str, meta: Value) -> InFile {
    file(format!("{dir}/meta.json"), meta.to_string())
}

#[test]
fn capture_vibe() {
    const WS: &str = "/tmp/c14-vibe-capture";
    let managed_id = format!("managed-{VIBE_UUID}");
    let meta =
        json!({"session_id": VIBE_UUID, "environment": {"working_directory": WS}, "stats": {}});
    let stats: Value = serde_json::from_str(VIBE_SAMPLE_STATS).unwrap();
    let scenarios = vec![
        Scenario {
            name: "captures_assistant_text_and_skips_injected_reasoning_and_non_assistant",
            workspace: WS,
            files: vec![vibe_messages(VIBE_DIR), vibe_meta(VIBE_DIR, meta.clone())],
            register: vec![reg(WS, VIBE_UUID)],
            polls: vec![
                poll(Some(VIBE_UUID), Some("hub-1")),
                poll(Some(VIBE_UUID), Some("hub-1")),
            ],
        },
        Scenario {
            name: "managed_hub_id_resolves_to_the_stripped_uuid_log",
            workspace: WS,
            files: vec![vibe_messages(VIBE_DIR), vibe_meta(VIBE_DIR, meta.clone())],
            register: vec![managed(WS, &managed_id)],
            polls: vec![poll(Some(&managed_id), None)],
        },
        Scenario {
            name: "directory_name_resolves_and_self_registers_the_meta_session_id",
            workspace: WS,
            files: vec![vibe_messages(VIBE_DIR), vibe_meta(VIBE_DIR, meta.clone())],
            register: vec![],
            polls: vec![poll(Some(VIBE_DIR), None)],
        },
        Scenario {
            name: "missing_transcript_is_a_noop",
            workspace: "/tmp/does-not-exist-c14",
            files: vec![],
            register: vec![],
            polls: vec![poll(Some(VIBE_UUID), None), poll(None, None)],
        },
        Scenario {
            name: "capture_records_meta_spend_and_missing_meta_writes_none",
            workspace: "/tmp/c6-vibe-spend-hook",
            files: vec![
                file(
                    format!("{VIBE_DIR}/messages.jsonl"),
                    "{\"role\":\"assistant\",\"content\":\"hello from vibe\"}\n",
                ),
                vibe_meta(VIBE_DIR, json!({"session_id": "sess-hook", "stats": stats})),
                file(
                    "session_20260909_130000_bare/messages.jsonl",
                    "{\"role\":\"assistant\",\"content\":\"no meta yet\"}\n",
                ),
            ],
            register: vec![],
            polls: vec![
                poll(Some("sess-hook"), Some("hub-hook")),
                poll(Some("sess-hook"), Some("hub-hook")),
                poll(Some("session_20260909_130000_bare"), Some("hub-bare")),
            ],
        },
    ];
    let cases = capture_cases("vibe", scenarios, &|root, store, ws, disk, hub_session| {
        harness::vibe::capture_vibe_session_from(root, store, ws, disk, hub_session)
            .map(outcome_json)
    });
    record("capture_vibe.json", cases);
}

/// Vibe `meta.json` spend: each step (re)writes one session directory's
/// `meta.json` (or none) and records. Output: the audit rows each step added and,
/// at the end, the latest durable absolute key per session id.
#[test]
fn spend_vibe() {
    struct Step {
        dir: &'static str,
        meta: Option<Value>,
        capture: Option<&'static str>,
        hub_session: Option<&'static str>,
    }
    fn step(
        dir: &'static str,
        meta: Value,
        capture: Option<&'static str>,
        hub_session: Option<&'static str>,
    ) -> Step {
        Step {
            dir,
            meta: Some(meta),
            capture,
            hub_session,
        }
    }
    let sample: Value = serde_json::from_str(VIBE_SAMPLE_STATS).unwrap();
    let cases: Vec<(&str, Vec<Step>, Vec<&str>)> = vec![
        (
            "documented_sample_records_session_totals_and_repoll_writes_nothing",
            vec![
                step("a", json!({"session_id": "sess-sample", "stats": sample}), Some("capture-ignored"), Some("hub-1")),
                Step { dir: "a", meta: None, capture: Some("capture-ignored"), hub_session: Some("hub-1") },
            ],
            vec!["sess-sample", "capture-ignored"],
        ),
        (
            "later_snapshot_records_only_the_increase",
            vec![
                step("a", json!({"session_id": "sess-delta", "stats": sample}), None, Some("hub-delta")),
                step("a", json!({"session_id": "sess-delta", "stats": {
                    "steps": 4, "session_prompt_tokens": 5100, "session_completion_tokens": 90,
                    "session_cached_tokens": 2048, "context_tokens": 9000,
                    "last_turn_prompt_tokens": 200, "last_turn_completion_tokens": 15
                }}), None, Some("hub-delta")),
            ],
            vec!["sess-delta"],
        ),
        (
            "dropped_prompt_counter_records_the_new_value",
            vec![
                step("a", json!({"session_id": "sess-reset", "stats": {"session_prompt_tokens": 4967, "session_completion_tokens": 40, "session_cached_tokens": 2048}}), None, None),
                step("a", json!({"session_id": "sess-reset", "stats": {"session_prompt_tokens": 1000, "session_completion_tokens": 40, "session_cached_tokens": 2048}}), None, None),
            ],
            vec!["sess-reset"],
        ),
        (
            "missing_prompt_stays_absent_and_no_stats_writes_nothing",
            vec![
                step("a", json!({"session_id": "sess-partial"}), Some("sess-partial"), None),
                step("a", json!({"session_id": "sess-partial", "stats": {"steps": 1, "context_tokens": 99, "session_completion_tokens": 12, "last_turn_prompt_tokens": 4}}), Some("sess-partial"), None),
            ],
            vec!["sess-partial"],
        ),
        (
            "second_session_is_not_updated_by_the_first",
            vec![
                step("first", json!({"session_id": "sess-a", "stats": {"session_prompt_tokens": 10, "session_completion_tokens": 1}}), Some("capture-a"), Some("hub-a")),
                step("second", json!({"stats": {"session_prompt_tokens": 100, "session_completion_tokens": 4}}), Some("capture-b"), Some("hub-b")),
                Step { dir: "first", meta: None, capture: Some("capture-a"), hub_session: Some("hub-a") },
            ],
            vec!["sess-a", "capture-a", "capture-b"],
        ),
        (
            "explicit_zero_records_and_invalid_numbers_stay_absent",
            vec![
                step("a", json!({"session_id": "sess-zero", "stats": {"session_prompt_tokens": 0, "session_completion_tokens": -3, "session_cached_tokens": 4294967296u64}}), None, None),
                step("a", json!({"session_id": "sess-zero", "stats": {"session_prompt_tokens": "12", "session_completion_tokens": 1.5, "session_cached_tokens": 2}}), None, None),
            ],
            vec!["sess-zero"],
        ),
        (
            "review_counter_reset_can_revisit_a_previously_recorded_absolute",
            [10, 20, 10, 20]
                .into_iter()
                .map(|v| step("a", json!({"session_id": "review-reset", "stats": {"session_prompt_tokens": v}}), None, None))
                .collect(),
            vec!["review-reset"],
        ),
        (
            "review_partial_snapshots_retain_last_known_buckets",
            [
                json!({"session_prompt_tokens": 10, "session_completion_tokens": 1}),
                json!({"session_completion_tokens": 2}),
                json!({"session_prompt_tokens": 10, "session_completion_tokens": 3}),
            ]
            .into_iter()
            .map(|stats| step("a", json!({"session_id": "review-partial", "stats": stats}), None, None))
            .collect(),
            vec!["review-partial"],
        ),
        (
            "no_session_id_anywhere_writes_nothing",
            vec![step("a", json!({"stats": {"session_prompt_tokens": 5}}), None, None)],
            vec![],
        ),
    ];
    let mut out = Vec::new();
    for (name, steps, sessions) in cases {
        let tmp = tempfile::tempdir().unwrap();
        let store = HubStore::open(tmp.path().join("hub")).unwrap();
        let mut steps_in = Vec::new();
        let mut steps_out = Vec::new();
        let mut seen = 0;
        for s in &steps {
            let dir = tmp.path().join("sessions").join(s.dir);
            fs::create_dir_all(&dir).unwrap();
            if let Some(meta) = &s.meta {
                fs::write(dir.join("meta.json"), meta.to_string()).unwrap();
            }
            harness::vibe_spend::record_vibe_session_spend(
                &store,
                &dir.join("messages.jsonl"),
                s.capture,
                s.hub_session,
            );
            let rows = usage_rows(&store);
            steps_out.push(json!({"rows_added": rows[seen..].to_vec()}));
            seen = rows.len();
            steps_in.push(json!({
                "dir": s.dir,
                "meta_json": s.meta.as_ref().map(Value::to_string),
                "capture_session_id": s.capture,
                "hub_session_id": s.hub_session,
            }));
        }
        let keys: serde_json::Map<String, Value> = sessions
            .iter()
            .map(|id| {
                (
                    id.to_string(),
                    json!(store.latest_absolute_spend_key(id).unwrap()),
                )
            })
            .collect();
        out.push(json!({
            "name": name,
            "input": {"steps": steps_in, "key_sessions": sessions},
            "output": {"steps": steps_out, "latest_absolute_keys": keys},
        }));
    }
    record("spend_vibe.json", out);
}
