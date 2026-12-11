//! Golden recorder, lane P1 unit `store_work` (docs/planning/dashboard-migration.md §7).
//!
//! Replays `fixtures/golden/store_work/_script.json` per family on a fresh tempdir hub and
//! writes `{family, step, input, output | error}` cases to one `<tauri command>.json` per
//! command. Replay and normalization rules: the README beside the fixtures.

use crate::golden::{check_or_record, fixture_path, Normalizer};
use crate::os_tool::{self, decide, OsToolDecision, OsToolRequest};
use crate::schedule_trigger::{status_at, CommandOutput, CommandRunner};
use crate::*;
use serde::{de::DeserializeOwned, Serialize};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::fmt::Display;
use std::path::{Path, PathBuf};

const AREA: &str = "store_work";
/// Output fields that differ per run: wall-clock spans become 0, audit SHA-256s `<sha256>`.
const VOLATILE_NUMBERS: &[&str] = &["age_seconds", "duration_seconds"];
const HASH_KEYS: &[&str] = &["content_hash", "event_hash", "previous_hash"];
type Out = Result<Value, String>;

fn j<T: Serialize, E: Display>(r: Result<T, E>) -> Out {
    r.map(|t| serde_json::to_value(t).expect("serializable"))
        .map_err(|e| e.to_string())
}
fn e<T, E: Display>(r: Result<T, E>) -> Result<T, String> {
    r.map_err(|e| e.to_string())
}
fn s<'a>(v: &'a Value, k: &str) -> &'a str {
    v[k].as_str().unwrap_or_default()
}
fn o<'a>(v: &'a Value, k: &str) -> Option<&'a str> {
    v[k].as_str()
}
fn b(v: &Value, k: &str) -> bool {
    v[k].as_bool().unwrap_or_default()
}
fn de<T: DeserializeOwned>(v: &Value, k: &str) -> T {
    serde_json::from_value(v[k].clone()).unwrap_or_else(|err| panic!("script field {k}: {err}"))
}

struct Ctx {
    store: HubStore,
    root: PathBuf,
    home: PathBuf,
}

impl Ctx {
    fn inside(&self, path: &str) -> PathBuf {
        let path = PathBuf::from(path);
        assert!(path.starts_with(&self.root), "{path:?}");
        path
    }
    fn settings(&self, workspace: Option<&str>) -> EffectiveOrchestrationPolicy {
        let store = SettingsStore::open(&self.home);
        store.effective(workspace).orchestration
    }
}

/// Fake `systemctl --user`; the real user manager is never called.
struct Systemd(bool);
impl CommandRunner for Systemd {
    fn run(&self, program: &str, args: &[String]) -> Result<CommandOutput, String> {
        let up = self.0 && program == "systemctl";
        let verb = args.get(1).and_then(|a| a.strip_prefix("is-"));
        let down = Some("Failed to connect to bus: No such file or directory").filter(|_| !up);
        Ok(CommandOutput {
            success: up,
            stdout: verb.filter(|_| up).unwrap_or_default().into(),
            stderr: down.unwrap_or_default().into(),
        })
    }
}

/// One arm per command (plus `setup.*` seeds), mirroring its Tauri glue (defaults, `to_string`
/// errors) around the same hub call. Unformatted to fit the 500-line cap in one file.
#[rustfmt::skip]
fn dispatch(cx: &Ctx, cmd: &str, v: &Value) -> Out {
    let (st, a) = (&cx.store, &v["args"]);
    let (id, agent, agent_id) = (s(v, "id"), s(v, "agent"), s(v, "agent_id"));
    let (from, note, ws, role) = (o(v, "from"), o(v, "note"), o(v, "workspace"), s(v, "role_id"));
    let num = |k: &str| v[k].as_f64().unwrap_or_default();
    let list = |k: &str| de::<Option<Vec<String>>>(v, k);
    match cmd {
        // Workflow tasks, budgets and metrics (commands/hub/workflow.rs).
        "hub_create_task" => {
            let max = a["max_parallel"].as_u64().map_or(4, |n| n as u32);
            let gate = a["require_human_approval"].as_bool().unwrap_or(true);
            let steps: Vec<WorkflowStep> = de(a, "steps");
            j(st.create_task_with_parallel(s(a, "title"), o(a, "workspace"), &steps, max, gate))
        }
        "hub_list_tasks" => j(st.list_tasks(e(o(v, "status").map(TaskStatus::parse).transpose())?)),
        "hub_get_task" => j(e(st.get_task(id))?.ok_or(format!("task not found: {id}"))),
        "hub_advance_task" => j(st.advance_task(id, from, note)),
        "hub_cancel_task" => j(st.cancel_task(id)),
        "hub_complete_parallel_member" => j(st.complete_parallel_member(id, agent, note)),
        "hub_retry_task" => j(st.retry_task(id, from, note)),
        "hub_set_agent_budget" => j(st.set_agent_budget(agent, num("limit"))),
        "hub_get_budget" => j(st.get_budget(agent)),
        "hub_list_agent_metrics" => j(st.list_agent_metrics()),
        "hub_record_agent_metrics" => {
            let n = |k: &str| v[k].as_i64().unwrap_or_default();
            let (lines, used) = (n("lines_written"), n("tokens_used"));
            j(st.record_agent_metrics(agent, lines, used, n("tokens_cached"), n("output_chars")))
        }
        "hub_record_budget_usage" => j(st.record_budget_usage(agent, num("amount"))),
        "hub_consume_budget" => j(st.try_consume_budget(agent, num("amount"))),
        "hub_gate_provider_call" => {
            let (who, task) = (s(a, "agent"), o(a, "task").map(String::from));
            let session = o(a, "work_session_id").map(String::from);
            let mut stamp = SliceStamp::registered(task, session, Some(who.to_string()));
            let attribution = o(a, "attribution").map(|r| Attribution::parse(Some(r)));
            stamp.attribution = attribution.unwrap_or(stamp.attribution);
            let amount = a["amount"].as_f64().unwrap_or(DEFAULT_PROVIDER_CALL_UNITS);
            let (obj, done, miss) = (s(a, "objective"), s(a, "completed"), s(a, "missing"));
            j(st.gate_provider_call(who, amount, &stamp, obj, done, miss, o(a, "delegate_to")))
        }
        "hub_resume_agent" => j(st.resume_agent(agent)),
        "hub_pause_for_budget" => j(st.pause_for_budget(s(a, "agent"), o(a, "task"),
            s(a, "objective"), s(a, "completed"), s(a, "missing"), o(a, "delegate_to"))),
        "hub_record_shutdown" => j(st.record_shutdown(s(a, "agent"), o(a, "task"),
            s(a, "objective"), s(a, "reason"), o(a, "delegate_to"))),
        // Activity, timeline, scorecard (`visibility`: fixture-only override of settings.toml).
        "hub_get_activity_view" => {
            j(st.get_activity_view(&de::<Option<_>>(v, "filter").unwrap_or_default()))
        }
        "hub_get_task_timeline" => j(st.get_task_timeline(s(v, "task_id"))),
        "hub_get_scorecard" => {
            let store = SettingsStore::open(&cx.home);
            let settings = store.snapshot().orchestration.scorecard_visibility;
            let visibility = o(v, "visibility").map_or(settings, |_| de(v, "visibility"));
            j(st.get_scorecard(o(v, "caller_agent_id"), visibility))
        }
        // Oversight; the owner path acts as "human".
        "hub_set_oversight_role" => j(st.set_oversight_role("human", agent_id, o(v, "role"))),
        "hub_set_oversight_exception_authority" => j(st.set_oversight_exception_authority("human",
            b(v, "delegated_lead"))),
        "hub_grant_oversight_exception" => j(st.grant_oversight_exception(s(v, "granted_by"),
            &de(v, "request"))),
        "hub_revoke_oversight_exception" => j(st.revoke_oversight_exception(s(v, "actor"),
            s(v, "grant_id"), s(v, "reason"))),
        "hub_graduate_trial" => j(st.graduate_trial(s(v, "actor"), agent_id, s(v, "to_role"),
            s(v, "reason"))),
        // Schedule. The tick's `now` is fixture-only: the command uses the wall clock and runs
        // a live quota probe only for stop_on_quota_exhausted tasks (none in the script).
        "hub_schedule_create" => {
            let by = o(v, "caller_agent_id").filter(|c| !c.trim().is_empty()).unwrap_or("human");
            let timeout = a["response_timeout_secs"].as_i64().unwrap_or(3600);
            let max = a["max_attempts"].as_u64().expect("max_attempts") as u32;
            let gates = de::<Option<_>>(a, "gate_criteria").unwrap_or_default();
            let combinator = de::<Option<_>>(a, "gate_combinator").unwrap_or_default();
            let budget = de::<Option<_>>(a, "budget").unwrap_or_default();
            j(st.create_scheduled_task_with_handoff(s(a, "name"), s(a, "instruction"),
                de(a, "target"), s(a, "workspace"), s(a, "fire_at"), de(a, "repeat_interval_secs"),
                timeout, gates, combinator, budget, max, o(a, "deadline"), by,
                de(a, "handoff_metadata"), o(a, "context_filter")))
        }
        "hub_schedule_list" => j(st.list_scheduled_tasks()),
        "hub_schedule_get" => j(st.get_scheduled_task(id)),
        "hub_schedule_cancel" => j(st.cancel_scheduled_task(id)),
        "hub_schedule_tick" => j(st.tick_scheduled_tasks(s(v, "now"))),
        "settings_schedule_trigger_status" => {
            let unit_dir = cx.inside(s(v, "unit_dir"));
            Ok(json!(status_at(&unit_dir, &Systemd(b(v, "systemd_available")))))
        }
        // Agents store and avatar metadata.
        "hub_init" | "hub_get_data_dir" => Ok(json!(st.data_dir().display().to_string())),
        "hub_list_agents" => j(st.list_agents()),
        "hub_upsert_agent_card" => j(st.upsert_agent_card(agent, &de(v, "card"))),
        "hub_set_agent_display_name" => j(st.set_agent_display_name(agent_id,
            s(v, "display_name"))),
        "hub_set_agent_role" => j(st.set_agent_role(agent_id, o(v, "role"))),
        "hub_set_agent_avatar" => {
            let data = b64_decode(s(a, "dataBase64"));
            j(st.set_agent_avatar(s(a, "agentId"), s(a, "filename"), s(a, "mime"), &data))
        }
        "hub_clear_agent_avatar" => j(st.clear_agent_avatar(agent_id)),
        // Workspaces; script paths are absolute (tilde expansion is src-tauri glue).
        "hub_list_workspaces" => j(st.list_workspaces()),
        "hub_save_workspace" => j(st.save_workspace(o(v, "id"), s(v, "name"), s(v, "path"),
            o(v, "link_session_id"))),
        "hub_delete_workspace" => j(st.delete_workspace(id)),
        // Attachments; save_to_path writes only inside the tempdir.
        "hub_save_attachment" => {
            let data = b64_decode(s(a, "dataBase64"));
            j(st.save_attachment(s(a, "filename"), s(a, "mime"), &data))
        }
        "hub_get_attachment" => Ok(e(st.read_attachment(id))?.map_or(Value::Null,
            |(record, data)| json!({"record": record, "data_base64": b64_encode(&data)}))),
        "hub_save_attachment_to_path" => {
            let (target, id) = (cx.inside(s(a, "targetPath")), s(a, "id"));
            let found = e(st.read_attachment(id))?;
            let (_, data) = found.ok_or(format!("Attachment not found: {id}"))?;
            let failed = |err| format!("Failed to write attachment to {}: {err}", target.display());
            j(std::fs::write(&target, data).map_err(failed))
        }
        // Board: `gh` is never called; this is the "GitHub unavailable" branch.
        "hub_list_project_board" => {
            let err = format!("GitHub project unavailable ({})", s(v, "github_error"));
            let mut board = match st.load_github_board_cache() {
                Ok(Some((at, mut cached))) => {
                    cached.notice = Some(format!("{err}. Showing cached board from {at}."));
                    cached
                }
                _ => empty_project_board(Some(format!("{err}. Showing Hub-only cards."))),
            };
            e(st.apply_overlays(&mut board))?;
            e(st.merge_internal_cards(&mut board))?;
            Ok(json!(board))
        }
        "hub_move_board_card" => match (s(v, "status").trim().is_empty(), s(v, "kind")) {
            (true, _) => Err("status is required".into()),
            (false, "internal") => j(st.set_internal_board_status(id, s(v, "status"))),
            _ if v["url"].is_null() => Err("github cards need an issue url".into()),
            _ => panic!("a GitHub card move would call gh"),
        },
        "hub_create_internal_board_card" => {
            let (status, who) = (o(v, "status").unwrap_or("Backlog"), list("assignees"));
            let who = who.unwrap_or_default();
            j(st.upsert_internal_board_card(s(v, "title"), status, &who, o(v, "deadline")))
        }
        "hub_set_board_overlay" => {
            let (who, by) = (list("assignees"), Some(o(v, "deadline")));
            if o(v, "kind") == Some("internal") {
                let card = o(v, "id").ok_or("internal cards need an id")?;
                return j(st.set_internal_board_meta(card, who.as_deref(), by));
            }
            let issue = v["issue_number"].as_i64().ok_or("github cards need an issue number")?;
            j(st.set_board_overlay(issue, who.as_deref(), by))
        }
        // Store half of hub_set_branch_issue; the command then lists git branches and asks gh.
        "hub_set_branch_issue" => {
            let ws = s(v, "workspace");
            if !Path::new(ws).is_absolute() { Err("workspace must be an absolute path")?; }
            e(st.set_branch_issue_link(ws, s(v, "branch"), v["issue_number"].as_i64()))?;
            j(st.list_branch_issue_links(ws))
        }
        // Wake policy, standing policy and agent budgets (settings/standing_policy.rs).
        "hub_get_wake_policy" => j(st.get_wake_policy()),
        "hub_set_wake_policy" => {
            let policy: WakePolicy = de(v, "policy");
            e(st.set_wake_policy(&policy)).map(|_| json!(policy))
        }
        "settings_get_standing_policy" | "settings_set_confirm_wakes"
        | "settings_set_allow_auto_wake" => {
            let mut policy = e(st.get_wake_policy())?;
            let setter = cmd.strip_prefix("settings_set_");
            if let Some(field) = setter {
                match field {
                    "confirm_wakes" => policy.default_requires_human_gate = b(v, "value"),
                    _ => policy.allow_auto_wake = b(v, "value"),
                }
                e(st.set_wake_policy(&policy))?;
                let audit = format!("orchestration.{field}");
                e(st.record_settings_audit_event(&audit, "global", "update"))?;
            }
            let orchestration = cx.settings(if setter.is_some() { None } else { ws });
            Ok(json!({"confirm_wakes": policy.default_requires_human_gate,
                "allow_auto_wake": policy.allow_auto_wake, "orchestration": orchestration}))
        }
        "settings_list_agent_budgets" => j(st.list_agent_budgets()),
        "settings_set_agent_budget" => {
            let status = e(st.set_agent_budget(agent_id, num("limit_units")))?;
            e(st.record_settings_audit_event("orchestration.agent_budget", agent_id, "update"))?;
            Ok(json!(status))
        }
        // OS tool: only requests policy denies or parks, only approvals that fail pre-spawn.
        "hub_run_os_tool" => {
            for (path, label) in [(Some(s(v, "cwd")), "cwd"), (ws, "workspace")] {
                if path.is_some_and(|p| !Path::new(p).is_absolute()) {
                    return Err(format!("{label} must be an absolute path"));
                }
            }
            let strictness = cx.settings(ws).sandbox_strictness;
            let (program, args, cwd) = (s(v, "program").into(), de(v, "args"), s(v, "cwd").into());
            let request = OsToolRequest { program, args, cwd, workspace: ws.map(String::from) };
            assert_ne!(decide(&request, strictness), OsToolDecision::Allow, "would execute");
            let stamp = de::<Option<SliceStamp>>(v, "stamp").unwrap_or_default();
            j(os_tool::submit(st, request, strictness, os_tool::DEFAULT_TIMEOUT, stamp))
        }
        "hub_approve_os_tool" => {
            if let Ok(event) = st.get_audit_event(s(v, "audit_id")) {
                let pending = event.operation == "os_tool.proposed" && event.status == "pending";
                assert!(!pending, "would execute");
            }
            j(os_tool::approve(st, s(v, "audit_id"), os_tool::DEFAULT_TIMEOUT))
        }
        // Roles (settings/roles.rs).
        "hub_upsert_role" => {
            let quota = a["dailyUngatedQuota"].as_i64();
            let fanout = a["maxBroadcastRecipients"].as_i64();
            let (archive, roles) = (b(a, "canArchiveMessages"), b(a, "canUpdateAgentRoles"));
            let duties: Vec<String> = de(a, "responsibilities");
            j(st.upsert_role(s(a, "id"), s(a, "displayName"), quota, fanout, archive, roles,
                b(a, "canAllocateTasks"), &duties))
        }
        "hub_get_role" => j(st.get_role(id)),
        "hub_list_roles" => j(st.list_roles()),
        "hub_delete_role" => j(st.delete_role(id)),
        "hub_assign_agent_role" => j(st.assign_agent_role(agent_id, role)),
        "hub_unassign_agent_role" => j(st.unassign_agent_role(agent_id, role)),
        "hub_list_agent_roles" => j(st.list_agent_roles(agent_id)),
        "hub_effective_agent_permissions" => j(st.effective_agent_permissions(agent_id, ws)),
        "hub_gate_quota_used_today" => j(st.gate_quota_used_today(agent_id)),
        "hub_set_role_provider_default" => {
            j(st.set_role_provider_default(s(v, "provider"), ws, role))
        }
        "hub_list_role_provider_defaults" => j(st.list_role_provider_defaults()),
        "hub_list_pending_gate_approvals" => j(st.list_pending_gate_approvals(o(v, "status"))),
        "hub_resolve_gate_approval" => j(st.resolve_gate_approval(id, b(v, "approve"))),
        // Seed steps: not commands, not written to fixtures.
        "setup.upsert_agent" => j(st.upsert_agent(id, s(v, "display_name"))),
        "setup.set_team_member" => j(st.set_team_member(id, b(v, "enrolled"))),
        "setup.send_tagged_message_gated" => j(st.send_tagged_message_gated(s(v, "from"),
            &de::<Vec<String>>(v, "to"), b(v, "is_task"), b(v, "is_wake"), s(v, "body"),
            None, None, None, None)),
        "setup.save_github_board_cache" => j(st.save_github_board_cache(&de(v, "board"))),
        "setup.set_audit_status" => j(st.set_audit_status(id, s(v, "status"))),
        "setup.write_file" => {
            let path = cx.inside(s(v, "path"));
            e(std::fs::create_dir_all(path.parent().expect("parent")))?;
            j(std::fs::write(path, s(v, "contents")))
        }
        other => panic!("unknown script command {other}"),
    }
}

const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

fn b64_encode(data: &[u8]) -> String {
    let mut out = String::new();
    for chunk in data.chunks(3) {
        let n = (0..3).fold(0u32, |n, k| n << 8 | *chunk.get(k).unwrap_or(&0) as u32);
        for k in 0..4 {
            let c = B64[(n >> (18 - 6 * k) & 63) as usize] as char;
            out.push(if k <= chunk.len() { c } else { '=' });
        }
    }
    out
}

fn b64_decode(text: &str) -> Vec<u8> {
    let six = |c: u8| B64.iter().position(|&x| x == c).expect("script base64") as u32;
    let sextets: Vec<u32> = text.bytes().filter(|&c| c != b'=').map(six).collect();
    let mut out = Vec::new();
    for chunk in sextets.chunks(4) {
        let n = (0..4).fold(0u32, |n, k| n << 6 | chunk.get(k).unwrap_or(&0));
        out.extend((0..chunk.len() - 1).map(|k| (n >> (16 - 8 * k)) as u8));
    }
    out
}

/// `YYYY-MM-DDTHH:MM:SS[.f](Z|±HH:MM)` at byte `at`, or the handoff file-name form where `:`
/// and `.` became `-`. Returns the end offset and the RFC 3339 text it stands for.
fn ts_at(text: &str, at: usize) -> Option<(usize, String)> {
    let bytes = &text.as_bytes()[at..];
    let digit = |k: usize| bytes.get(k).is_some_and(u8::is_ascii_digit);
    let is = |k: usize, c: u8| bytes.get(k) == Some(&c);
    let sep = if is(13, b'-') { b'-' } else { b':' };
    let digits = [0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18];
    let punct = [(4, b'-'), (7, b'-'), (10, b'T'), (13, sep), (16, sep)];
    if !(digits.iter().all(|&k| digit(k)) && punct.iter().all(|&(k, c)| is(k, c))) {
        return None;
    }
    let t = &text[at..];
    let mut out = format!("{}:{}:{}", &t[..13], &t[14..16], &t[17..19]);
    let mut end = 19;
    if is(end, if sep == b'-' { b'-' } else { b'.' }) && digit(end + 1) {
        let start = end + 1;
        let run = bytes[start..].iter().take_while(|c| c.is_ascii_digit());
        end = start + run.count();
        out = format!("{out}.{}", &t[start..end]);
    }
    let zone = [1, 2, 4, 5].iter().all(|&k| digit(end + k)) && is(end + 3, sep);
    if is(end, b'Z') {
        (out, end) = (out + "Z", end + 1);
    } else if (is(end, b'+') || is(end, b'-')) && zone {
        out = format!("{out}{}:{}", &t[end..end + 3], &t[end + 4..end + 6]);
        end += 6;
    } else {
        return None;
    }
    chrono::DateTime::parse_from_rfc3339(&out).ok()?;
    Some((at + end, out))
}

/// Output strings: embedded timestamps first (so they share the Normalizer's `<ts:N>`
/// numbering), then the Normalizer. Input strings keep RFC 3339 literals.
fn scrub(norm: &mut Normalizer, text: &str, output: bool) -> String {
    if !output && chrono::DateTime::parse_from_rfc3339(text).is_ok() {
        return text.to_string();
    }
    let (mut out, mut at) = (String::new(), 0);
    while at < text.len() {
        if let Some((end, ts)) = ts_at(text, at).filter(|_| output) {
            out.push_str(&norm.normalize_str(&ts));
            at = end;
        } else {
            let c = text[at..].chars().next().expect("char boundary");
            out.push(c);
            at += c.len_utf8();
        }
    }
    norm.normalize_str(&out)
}

fn walk(norm: &mut Normalizer, value: Value, output: bool) -> Value {
    match value {
        Value::String(text) => Value::String(scrub(norm, &text, output)),
        Value::Array(items) => items.into_iter().map(|x| walk(norm, x, output)).collect(),
        Value::Object(map) => Value::Object(
            map.into_iter()
                .map(|(k, x)| match (&x, output) {
                    (Value::Number(_), true) if VOLATILE_NUMBERS.contains(&&*k) => (k, json!(0)),
                    (Value::String(h), true) if h.len() == 64 && HASH_KEYS.contains(&&*k) => {
                        (k, json!("<sha256>"))
                    }
                    _ => (scrub(norm, &k, output), walk(norm, x, output)),
                })
                .collect(),
        ),
        other => other,
    }
}

/// Fills `@tmp`, `@hub` and `"$name"` (a value bound by an earlier step's `bind`).
fn subst(value: &Value, vars: &BTreeMap<String, Value>, cx: &Ctx) -> Value {
    let mut text = (value.to_string())
        .replace("@hub", &cx.home.display().to_string())
        .replace("@tmp", &cx.root.display().to_string());
    for (name, bound) in vars {
        text = text.replace(&format!("\"${name}\""), &bound.to_string());
    }
    assert!(!text.contains("\"$"), "unbound variable in {text}");
    serde_json::from_str(&text).expect("substituted input")
}

/// `/outer#/inner` reads `inner` from the JSON text found at `outer`.
fn bind(out: &Value, pointer: &str) -> Option<Value> {
    let (outer, inner) = pointer.split_once('#').unwrap_or((pointer, ""));
    let found = out.pointer(outer)?.clone();
    match inner {
        "" => Some(found),
        _ => serde_json::from_str::<Value>(found.as_str()?)
            .ok()?
            .pointer(inner)
            .cloned(),
    }
}

#[test]
fn record_store_work() {
    let script = std::fs::read_to_string(fixture_path(AREA, "_script.json")).expect("script");
    let script: Value = serde_json::from_str(&script).expect("script JSON");
    let mut files: BTreeMap<String, Vec<Value>> = BTreeMap::new();
    for family in script["families"].as_array().expect("families") {
        let name = family["name"].as_str().expect("family name");
        let tmp = tempfile::tempdir().expect("tempdir");
        let (root, home) = (tmp.path().to_path_buf(), tmp.path().join("hub"));
        let cx = Ctx {
            store: HubStore::open(&home).expect("fixture hub"),
            root,
            home,
        };
        let mut norm = Normalizer::new();
        norm.add_path(cx.root.display().to_string(), "<tmp>");
        norm.add_path(cx.home.display().to_string(), "<hub>");
        let mut vars = BTreeMap::new();
        let steps = family["steps"].as_array().expect("steps");
        for (step, item) in steps.iter().enumerate() {
            // Several stores stamp milliseconds; keep consecutive steps on distinct ones.
            std::thread::sleep(std::time::Duration::from_millis(3));
            let cmd = item["cmd"].as_str().expect("cmd");
            let input = subst(&item["input"], &vars, &cx);
            let result = dispatch(&cx, cmd, &input);
            let failed = item["expect"] == "error";
            assert_eq!(result.is_err(), failed, "{name} {step} {cmd}: {result:?}");
            for (var, pointer) in item["bind"].as_object().into_iter().flatten() {
                let out = result.as_ref().expect("bind needs an output");
                let found = bind(out, pointer.as_str().expect("pointer"));
                vars.insert(var.clone(), found.expect("bound value"));
            }
            if cmd.starts_with("setup.") {
                continue;
            }
            let input = walk(&mut norm, input, false);
            let mut case = json!({"family": name, "step": step, "input": input});
            match result {
                Ok(out) => case["output"] = walk(&mut norm, out, true),
                Err(err) => case["error"] = walk(&mut norm, Value::String(err), true),
            }
            files.entry(cmd.to_string()).or_default().push(case);
        }
    }
    for (cmd, cases) in files {
        let value = json!({"command": cmd, "cases": cases});
        check_or_record(AREA, &format!("{cmd}.json"), &value);
    }
}
