// ca-orchestrate core: the run form and its body, the /ca/events cursor, one run's state
// (lifecycle, prompts, the held POST reply), harness and llama.cpp rows, the Remote tab's
// parsers, and the approval rows. The os-tool proposal cases are the React tests of
// src/components/common/__tests__/OsToolApprovalModal.test.tsx ("pendingOsToolProposals").

#include <iostream>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_approvals.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_core.hpp"
#include "screens/ca_orchestrate/ca_orchestrate_remote.hpp"
#include "screens/ca_orchestrate/temp_home.hpp"

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

using namespace rp::dashboard::ca_orchestrate;
using rp::dashboard::json_util::JsonValue;

JsonValue parsed(const std::string& text) {
  JsonValue v;
  rp::dashboard::json_util::json_parse(text, v);
  return v;
}

BusEvent event(int64_t seq, const std::string& topic, const std::string& payload) {
  return BusEvent{seq, topic, parsed(payload), "t"};
}

void test_run_form() {
  const auto roles = default_roles();
  check(roles.size() == 3 && roles[0].name == "Planner" && roles[1].model == "gpt-4o-mini",
        "DEFAULT_ROLES: Planner, Developer, Reviewer");
  check(providers().size() == 15 && providers().front().first == "openai" &&
            providers().back().second == "GitHub Copilot",
        "PROVIDERS in React's order");

  const std::string mcp = default_mcp_config("/home/me/ws");
  const JsonValue m = parsed(mcp);
  const JsonValue* fs = m.find("mcpServers") ? m.find("mcpServers")->find("filesystem") : nullptr;
  check(fs && fs->find("args")->as_array()->back().as_string() == "/home/me/ws",
        "defaultMcpConfig puts the workspace in the filesystem server");
  check(mcp.find("\n  \"mcpServers\": {\n    \"sequential-thinking\"") != std::string::npos,
        "defaultMcpConfig keeps JSON.stringify's order and two-space indent");
  check(parsed(default_mcp_config("./workspace")).find("mcpServers")->find("filesystem")
                ->find("args")->as_array()->back().as_string() == ".",
        "defaultMcpConfig: ./workspace becomes '.'");

  RunForm form;
  check(check_run_form(form) == "Write the task for the team first.", "a blank task is refused");
  form.task = "Ship it";
  check(check_run_form(form) == "Add at least one role.", "no roles is refused");
  form.roles = roles;
  form.roles[1].model = " ";
  check(check_run_form(form) == "Role Developer needs a provider and a model.", "a role needs a model");
  form.roles[1].model = "gpt-4o-mini";
  check(check_run_form(form) == "Set the workspace root first.", "a workspace is needed");
  form.work_dir = " /home/me/ws ";
  form.mcp_config = "{}";
  check(check_run_form(form).empty(), "a full form may go");
  form.roles[0].endpoint = " http://127.0.0.1:8080/v1 ";
  form.roles[0].endpoint_state = "disconnected";
  form.roles[0].prompt_file = "prompts/plan.md";

  const JsonValue body = parsed(run_body(form, "dash-1-1"));
  check(body.find("task_id")->as_string() == "dash-1-1" && body.find("task")->as_string() == "Ship it",
        "run body carries task and task_id");
  const JsonValue* config = body.find("config");
  check(config->find("work_dir")->as_string() == "/home/me/ws", "work_dir is trimmed");
  check(config->find("mcp_config")->as_string() == "{}", "mcp_config goes as text");
  const auto& first = *config->find("roles")->as_array()->front().find("config");
  check(first.find("endpoint")->as_string() == "http://127.0.0.1:8080/v1" &&
            first.find("endpoint_state")->as_string() == "disconnected" &&
            first.find("prompt_file")->as_string() == "prompts/plan.md" && first.find("rule_file")->is_null(),
        "ModelConfig fields: endpoint trimmed, state kept, unset files null");

  const auto back = roles_from_json(roles_to_json(form.roles));
  check(back.size() == 3 && back[0].endpoint_state == "disconnected" && back[0].prompt_file == "prompts/plan.md",
        "roles round-trip through their stored JSON");
  check(roles_from_json("[]").size() == 3 && roles_from_json("nope").size() == 3,
        "an empty or broken store falls back to DEFAULT_ROLES");

  check(make_task_id(1700000000000, 3) == "dash-1700000000000-3", "task id form");
  check(is_valid_task_id("dash-1-2_x") && !is_valid_task_id("a/b") && !is_valid_task_id(""),
        "task ids are [A-Za-z0-9_-]+");
  check(parsed(input_body("t1", "yes")).find("input")->as_string() == "yes", "input body");
  check(parsed(cancel_body("t1")).find("task_id")->as_string() == "t1", "cancel body");

  const auto models = parse_models(R"({"opencode":["a/b","c"],"ollama":["llama3",3]})");
  check(models.at("opencode").size() == 2 && models.at("ollama").size() == 1, "models: non-strings skipped");
}

void test_events_cursor() {
  EventCursor cursor;
  check(events_path(cursor, 20) == "/ca/events", "the first read has no cursor");
  auto r = apply_events_reply(cursor, CaReply{200, R"({"boot":"b1","events":[],"next":7})", {}});
  check(r.outcome == PollOutcome::kEvents && cursor.next == 7 && cursor.boot == "b1", "start from now");
  check(events_path(cursor, 20) == "/ca/events?after=7&wait=20&boot=b1", "then after, wait and boot");

  r = apply_events_reply(cursor, CaReply{200, R"({"boot":"b1","next":9,"events":[
      {"seq":8,"topic":"agent-event","payload":{"source":"Planner","event_type":"thought","content":"hm"},"at":"a"},
      {"seq":9,"topic":"task-lifecycle","payload":{"task_id":"x","status":"started","detail":null},"at":"b"}]})", {}});
  check(r.outcome == PollOutcome::kEvents && r.events.size() == 2 && cursor.next == 9 &&
            r.events[0].topic == "agent-event",
        "events come back in order and move the cursor");

  r = apply_events_reply(cursor, CaReply{410, R"({"error":"gone","boot":"b2","oldest":20,"latest":30})", {}});
  check(r.outcome == PollOutcome::kReset && cursor.next == 30 && cursor.boot == "b2",
        "410: reload and go on from latest");

  r = apply_events_reply(cursor, CaReply{200, R"({"boot":"b3","events":[],"next":2})", {}});
  check(r.outcome == PollOutcome::kReset && cursor.boot == "b3" && cursor.next == 2,
        "a new boot id is a restart");

  r = apply_events_reply(cursor, CaReply{0, {}, "Connection refused"});
  check(r.outcome == PollOutcome::kError && cursor.next == 2 &&
            r.error.find("not reachable") != std::string::npos,
        "no reply keeps the cursor");
}

void test_run_session() {
  RunSession run;
  check(run.phase() == RunPhase::kIdle && !run.live(), "idle at first");
  run.begin("dash-1-1", "Ship it");
  check(run.live() && run.task_id() == "dash-1-1", "begin makes it live");

  run.on_event(event(1, "task-lifecycle", R"({"task_id":"other","status":"failed","detail":"x"})"));
  check(run.phase() == RunPhase::kRunning, "another task's lifecycle is ignored");

  run.on_event(event(2, "agent-event", R"({"source":"Planner","event_type":"question","content":"Which DB?"})"));
  check(run.prompt().kind == Prompt::Kind::kQuestion && run.prompt().question == "Which DB?",
        "an ASK_USER question becomes the prompt");
  run.on_event(event(3, "agent-event", R"({"source":"User","event_type":"input","content":"Postgres"})"));
  check(run.prompt().kind == Prompt::Kind::kNone, "the input event answers it");

  run.on_event(event(4, "agent-event",
                     R"({"source":"System","event_type":"authorization","content":"{\"question\":\"Review?\",\"role\":\"Reviewer\"}"})"));
  check(run.prompt().kind == Prompt::Kind::kAuthorization && run.prompt().role == "Reviewer" &&
            run.prompt().question == "Review?",
        "an ASK_AGENT authorization carries role and question");
  run.on_input_sent();
  check(run.prompt().kind == Prompt::Kind::kNone, "an accepted input clears the prompt");

  run.on_cancel_sent();
  check(run.phase() == RunPhase::kCancelling && run.live(), "a cancel keeps the run live until it ends");
  run.on_run_reply(CaReply{400, R"({"error":"Task cancelled"})", {}});
  check(run.phase() == RunPhase::kCancelled && run.error() == "Task cancelled", "the held reply ends it");
  run.on_event(event(9, "agent-event", R"({"source":"Planner","event_type":"thought","content":"late"})"));
  check(run.log().back().content != "late", "agent events after the end are not this run's");

  RunSession ok;
  ok.begin("t2", "x");
  ok.on_event(event(5, "task-lifecycle", R"({"task_id":"t2","status":"finished","detail":null})"));
  check(ok.phase() == RunPhase::kFinished, "finished on the lifecycle event");
  ok.on_run_reply(CaReply{200, R"({"task_id":"t2","result":"All done"})", {}});
  check(ok.result() == "All done" && ok.phase() == RunPhase::kFinished, "the reply brings the result");

  RunSession failed;
  failed.begin("t3", "x");
  failed.on_event(event(6, "task-lifecycle", R"({"task_id":"t3","status":"failed","detail":"provider down"})"));
  check(failed.phase() == RunPhase::kFailed && failed.error() == "provider down", "failed with its detail");

  RunSession refused;
  refused.begin("t4", "x");
  refused.on_run_reply(CaReply{403, R"({"error":"overseer role required"})", {}});
  check(refused.phase() == RunPhase::kFailed &&
            refused.error() == "The run needs the overseer role (overseer role required)",
        "a 403 names the overseer role");
  RunSession missing;
  missing.begin("t5", "x");
  missing.on_run_reply(CaReply{501, R"({"error":"not ported yet: llm client"})", {}});
  check(missing.error() == "not ported yet: llm client", "a 501 keeps control's text");

  RunSession capped;
  capped.begin("t6", "x");
  for (int i = 0; i < 700; ++i) {
    capped.on_event(event(i, "agent-event", R"({"source":"a","event_type":"thought","content":"c"})"));
  }
  check(capped.log().size() == RunSession::kMaxLog, "the log is capped");

  LiveTasks live;
  live.on_event(event(1, "task-lifecycle", R"({"task_id":"a","status":"started"})"));
  live.on_event(event(2, "task-lifecycle", R"({"task_id":"b","status":"started"})"));
  live.on_event(event(3, "task-lifecycle", R"({"task_id":"a","status":"cancelled"})"));
  live.on_event(event(4, "task-lifecycle", R"({"task_id":"b","status":"finished"})"));
  check(live.ids() == std::vector<std::string>{"a"}, "live tasks: cancelled stays until it ends");
}

void test_harness_and_llama() {
  std::vector<HarnessSession> rows;
  check(parse_harness_sessions(R"([{"harness":"claude","workspace":"/w","disk_session_id":"channel",
      "leader_socket":null,"registered_at":"t","mode":"managed","state":"live","managed_pid":42,
      "writer_owner":null,"writer_acquired_at":null,"pid_alive":true},
      {"harness":"codex","workspace":"/x","disk_session_id":"d","mode":"observed","state":"live","managed_pid":null}])",
                                rows) &&
            rows.size() == 2 && rows[0].managed_pid == 42 && rows[0].pid_alive == true && !rows[1].managed_pid,
        "harness sessions parse");
  check(sessions_for(rows, "/w").size() == 1 && sessions_for(rows, "").size() == 2, "rows of one workspace");
  check(!parse_harness_sessions("{}", rows), "a non-array is refused");

  check(check_managed_start("claude", "rel/ws", "") ==
            "Set an absolute Workspace Root before registering a harness.",
        "start needs an absolute workspace");
  check(check_managed_start("grok", "/w", "x").find("leader session") != std::string::npos, "no Grok start");
  check(check_managed_start("muse", "/w", " ").find("Muse session UUID") != std::string::npos,
        "Muse needs its session id");
  check(check_managed_start("chat", "/w", "") ==
            "Start managed needs a real chat thread / conversation / disk session id. Do not invent a placeholder.",
        "chat needs its thread id");
  check(check_managed_start("gemini", "/w", "").empty(), "gemini mints its own id");
  check(parsed(managed_start_body("claude", "/w", "")).find("disk_session_id")->as_string() == "channel",
        "Claude starts on its channel");
  check(parsed(managed_start_body("cursor", "/w", " ")).find("disk_session_id")->as_string() == "new-session",
        "others start a new session");
  check(parse_start_outcome(R"({"start":{"harness":"claude","pid":5,"status":"started","detail":"ok"}})").started,
        "start outcome");
  check(!parse_start_outcome(R"({"start":{"status":"failed","detail":"no cli"}})").started, "failed start");
  check(parse_stop_outcome(R"({"harness":"claude","killed_pids":[5],"detail":"stopped 1"})").detail == "stopped 1",
        "stop outcome");
  // routes/harness.py managed/stop takes {harness, workspace}.
  const JsonValue stop = parsed(managed_stop_body("claude", "/w"));
  check(stop.is_object() && stop.as_object()->size() == 2 && stop.find("harness")->as_string() == "claude" &&
            stop.find("workspace")->as_string() == "/w",
        "stop body is {harness, workspace}");

  std::vector<LlamaJob> jobs;
  check(parse_llama_jobs(R"([{"sessionId":"s1","baseUrl":"http://127.0.0.1:8080","pid":9,"running":false,
      "exitCode":1,"log":"a\nb\nc\n"}])", jobs) &&
            jobs.size() == 1 && jobs[0].exit_code == 1 && !jobs[0].running && jobs[0].pid == 9,
        "llama.cpp jobs parse");
  check(log_tail("a\nb\nc\n", 2) == "b\nc" && log_tail("a", 5) == "a" && log_tail("", 3).empty(), "log tail");
  check(parse_port("8080") == 8080 && !parse_port("0") && !parse_port("70000") && !parse_port("80a"),
        "ports are 1..65535");
  check(parsed(llama_stop_body("s1")).find("session_id")->as_string() == "s1", "stop body");
}

// The shapes below are copied from the lanes writing these routes: P14's
// control/src/agents/listeners/__init__.py status() and routes/endpoint_link.py, and P15's
// control/src/agents/routes/remote.py (agent/claude-ca-p15-remote).
void test_remote() {
  check(remote_routes().size() == 17, "every Remote route is listed");
  int in_control = 0;
  for (const auto& row : remote_routes()) in_control += row.in_control ? 1 : 0;
  check(in_control == 3, "only the credential rows are in control on this branch");

  ListenersView view;
  check(parse_listeners(R"({"tcp":{"running":true,"address":"192.168.1.4:5555","bind":"0.0.0.0:5555",
      "connections":2,"running_tasks":[]},"a2a":{"running":false,"address":null}})", view),
        "listeners parse (P14 status())");
  check(view.tcp.running && view.tcp.connections == 2 &&
            listener_status(view.tcp) == "Server listening on 192.168.1.4:5555",
        "RemotePanel's listening line");
  check(!view.a2a.running && listener_status(view.a2a) == "Server not started", "a stopped listener");
  check(!parse_listeners("[]", view), "a non-object is refused");
  check(listener_status(ListenerState{}) == "Server not started", "RemotePanel's initial line");
  check(std::string(kListenerUnknown) == "Status unknown", "an unknown state is not shown as stopped");
  check(parse_address(R"("192.168.1.4:5555")") == "192.168.1.4:5555" && parse_address(R"("10.0.0.2")") == "10.0.0.2" &&
            parse_address("null").empty() && parse_address(R"({"address":"a"})").empty(),
        "start and GET /ca/listeners/ip answer a JSON string");
  const JsonValue a2a = parsed(a2a_start_body("", 9000));
  check(a2a.find("bind")->is_null() && a2a.find("port")->as_int() == 9000, "a2a start body");
  check(std::string(kListenersIpPath) == "/ca/listeners/ip", "server ip route");

  check(std::string(kEndpointConnectPath) == "/ca/endpoint/connect" &&
            std::string(kEndpointDisconnectPath) == "/ca/endpoint/disconnect",
        "P14's endpoint link paths");
  check(health_path("http://h:1/v1", "connected") ==
            "/ca/endpoint/health?endpoint=http%3A%2F%2Fh%3A1%2Fv1&endpoint_state=connected",
        "health path encodes the endpoint");
  check(health_path("http://h", "disconnected") == "/ca/endpoint/health?endpoint=http%3A%2F%2Fh&endpoint_state=disconnected" &&
            health_path("http://h", "bogus") == "/ca/endpoint/health?endpoint=http%3A%2F%2Fh&endpoint_state=connected",
        "health path carries the link state");
  check(credential_status_path("http://h") == "/ca/endpoint/credential?endpoint=http%3A%2F%2Fh",
        "credential status path");
  check(parsed(credential_set_body("http://h", "k")).find("api_key")->as_string() == "k", "credential body");
  check(parsed(endpoint_body("http://h")).find("endpoint")->as_string() == "http://h", "connect body");
  EndpointLink link;
  check(parse_endpoint_link(R"({"endpoint":"http://h","state":"disconnected","owns_process":false})", link) &&
            link.state == "disconnected",
        "endpoint link parse");
  EndpointHealth health;
  check(parse_endpoint_health(R"({"kind":"authentication_required","status":401,"message":"m"})", health) &&
            health.status == 401 && health_label(health) == "Key required" &&
            health_tone(health) == rp::dashboard::ca_overview_ops::Tone::kWarn,
        "endpoint health parse");
  check(parse_credential_status(R"({"is_set":true})") == true && !parse_credential_status("[]"),
        "credential status parse");

  // P15 _telegram_status(): {token, bound: [BoundUser.to_json()], running, started_at, stopped_at, error}.
  RemoteStatus status;
  check(parse_remote_status(kTelegram, R"({"token":"missing","bound":[{"user_id":7,"chat_id":-70,
      "username":"cross","bound_at":"t"}],"running":false,"started_at":null,"stopped_at":null,"error":null})", status) &&
            status.token_set == false && status.bound.size() == 1 && status.bound[0].user_id == "7" &&
            status.bound[0].target_id == "-70" && status.running == false && runner_label(status) == "Bot stopped",
        "telegram status parse");
  // P15 _discord_user(): snowflakes are strings; 9007199254740993 is 2^53 + 1.
  check(parse_remote_status(kDiscord, R"({"token":"set","bound":[{"user_id":"9007199254740993",
      "channel_id":"1180000000000000001","username":null,"bound_at":"t"}],"running":true,
      "started_at":"2026-12-11T09:00:00+00:00","stopped_at":null,"error":null})", status) &&
            status.token_set == true && status.bound[0].user_id == "9007199254740993" &&
            status.bound[0].target_id == "1180000000000000001" && status.bound[0].username.empty() &&
            runner_label(status) == "Bot running since 2026-12-11T09:00:00+00:00",
        "discord status parse keeps every digit");
  check(parse_remote_status(kDiscord, R"({"token":"set","bound":[],"running":false,"error":"401 Unauthorized"})",
                            status) &&
            runner_label(status) == "Bot stopped: 401 Unauthorized",
        "a runner that stopped on an error says so");
  check(parse_remote_status(kTelegram, R"({"bound":[]})", status) && !status.running && runner_label(status).empty(),
        "no runner fields: nothing to say");

  check(remote_pair_body(kTelegram, "") == "{}", "telegram pairs with no argument");
  check(remote_pair_body(kDiscord, "1180000000000000001") == R"({"channel":"1180000000000000001"})",
        "discord pairs in a channel given as a decimal string");
  check(!remote_pair_body(kDiscord, "") && !remote_pair_body(kDiscord, "12a") &&
            !remote_pair_body(kDiscord, "18446744073709551616") && !remote_pair_body(kDiscord, "-5"),
        "a channel id that is not a u64 is refused before it is sent");
  check(is_snowflake("18446744073709551615") && !is_snowflake("123456789012345678901"), "u64 bounds");
  check(remote_unbind_body(kTelegram, "7") == R"({"user_id":7})" &&
            remote_unbind_body(kTelegram, "-70") == R"({"user_id":-70})",
        "telegram unbinds by number (control's opt_int)");
  check(remote_unbind_body(kDiscord, "9007199254740993") == R"({"user_id":"9007199254740993"})",
        "discord unbinds by string, every digit kept");
  check(!remote_unbind_body(kTelegram, "") && !remote_unbind_body(kTelegram, " 7") &&
            !remote_unbind_body(kTelegram, "7x") && !remote_unbind_body(kDiscord, ""),
        "never an empty or null user_id (control reads null as everyone)");
  check(parse_pairing_code(R"({"code":"X1"})") == "X1" && parse_pairing_code(R"("X2")") == "X2", "pair reply");
  check(pairing_hint(kTelegram, "X1", "") == "pairing code X1 (10 minutes). DM the bot: /start X1",
        "telegram hint as the CLI prints it");
  check(pairing_hint(kDiscord, "X1", "99") == "pairing code X1 (10 minutes). In channel 99, post: /start X1",
        "discord hint names the channel");
  check(remote_status_path(kDiscord) == "/ca/remote/discord/status" &&
            remote_start_path(kTelegram) == "/ca/remote/telegram/start" &&
            remote_stop_path(kDiscord) == "/ca/remote/discord/stop" &&
            remote_pair_path(kDiscord) == "/ca/remote/discord/pair" &&
            remote_unbind_path(kTelegram) == "/ca/remote/telegram/unbind",
        "P15's remote paths");
}

AuditEvent audit(const std::string& id, const std::string& op, const std::string& status,
                 const std::string& process_json) {
  return AuditEvent{id, "/workspace", "/workspace", op, "2026-12-05T00:00:00Z", process_json, status};
}

void test_approvals() {
  const std::string git = R"({"kind":"os_tool","cmdline":["git","commit","-m","ship it","; rm -rf /"],"cwd":"/workspace/app"})";
  // "keeps each argument separate, including text that looks like a shell"
  auto list = pending_os_tool_proposals({audit("prop-git", "os_tool.proposed", "pending", git)});
  check(list.size() == 1 && list[0].program == "git" &&
            list[0].args == std::vector<std::string>{"commit", "-m", "ship it", "; rm -rf /"} &&
            list[0].cwd == "/workspace/app" && list[0].unreadable.empty(),
        "osToolProposal: arguments stay separate");
  // "ignores other operations and non-pending proposals"
  check(pending_os_tool_proposals({audit("ran", "os_tool.ran", "approved", git),
                                   audit("file", "os_tool.file_write", "pending", "{}"),
                                   audit("done", "os_tool.proposed", "approved", git)})
            .empty(),
        "osToolProposal: other operations and decided rows are skipped");
  // "refuses a command line that cannot be read"
  list = pending_os_tool_proposals({audit("bad", "os_tool.proposed", "pending", "{")});
  check(list.size() == 1 && list[0].unreadable.find("not valid JSON") != std::string::npos,
        "osToolProposal: unreadable JSON");
  list = pending_os_tool_proposals({audit("e", "os_tool.proposed", "pending", R"({"kind":"os_tool","cmdline":["git",""]})"),
                                    audit("k", "os_tool.proposed", "pending", R"({"kind":"shell","cmdline":["x"]})"),
                                    audit("c", "os_tool.proposed", "pending", R"({"kind":"os_tool","cmdline":["ls"]})")});
  check(list.size() == 3 && !list[0].unreadable.empty() && !list[1].unreadable.empty() &&
            list[2].unreadable.empty() && list[2].cwd == "/workspace",
        "osToolProposal: empty parts and other kinds refused; cwd falls back to the row's path");
  check(quarantine_path("prop-git") == "/ca/audit/prop-git/quarantine", "quarantine path");
  check(parsed(os_tool_approve_body("p")).find("audit_id")->as_string() == "p", "approve body");
  std::vector<AuditEvent> events;
  // JavaScript's typeof is "object" for an array, so osToolProposal.ts reaches the kind check.
  list = pending_os_tool_proposals({audit("arr", "os_tool.proposed", "pending", "[1,2]"),
                                    audit("num", "os_tool.proposed", "pending", "5")});
  check(list.size() == 2 && list[0].unreadable == "The stored command is not an os_tool record." &&
            list[1].unreadable == "The stored command is not a JSON object.",
        "osToolProposal: an array is not an os_tool record, a number is not an object");
  check(parse_audit_events(R"([{"id":"a","root_path":"/w","path":"/w","operation":"os_tool.proposed",
      "observed_at":"t","process_json":"{}","event_hash":"h","status":"pending"}])", events) &&
            events.size() == 1 && events[0].status == "pending",
        "audit events parse");

  std::vector<Wake> wakes;
  check(parse_wakes(R"([{"id":"w1","target_agent":"claude","message_id":"m1","reason":"task t1 stage 2/3",
      "status":"pending","requires_human_gate":true,"created_at":"c"},
      {"id":"w2","target_agent":"grok","message_id":null,"reason":"manual","status":"pending","requires_human_gate":true,"created_at":"c"},
      {"id":"w3","target_agent":"grok","message_id":null,"reason":"auto","status":"pending","requires_human_gate":false,"created_at":"c"}])",
                    wakes) && wakes.size() == 3,
        "wakes parse");
  check(task_of_wake(wakes[0]) == "t1" && task_of_wake(wakes[1]).empty(), "a handoff wake names its task");
  std::vector<rp::dashboard::ca_tasks::TaskRecord> tasks(3);
  tasks[0].id = "t1";
  tasks[0].status = "input_required";
  tasks[1].id = "t2";
  tasks[1].status = "running";
  tasks[2].id = "t3";
  tasks[2].status = "auth_required";
  const Gates gates = build_gates(tasks, wakes);
  check(gates.tasks.size() == 2 && gates.tasks[0].wakes.size() == 1 && gates.tasks[1].wakes.empty(),
        "waiting tasks hold their gated wakes");
  check(gates.other_wakes.size() == 1 && gates.other_wakes[0].id == "w2", "ungated wakes are left out");
  check(wake_resolve_path("w1") == "/ca/wakes/w1/resolve" &&
            parsed(wake_resolve_body(true)).find("status")->as_string() == "delivered" &&
            parsed(wake_resolve_body(false)).find("status")->as_string() == "cancelled",
        "resolve path and bodies");

  std::vector<OversightRow> rows;
  check(parse_oversight(R"([{"id":"claude","display_name":"Claude","oversight_role":"trial","effective_oversight_role":"reviewer"},
      {"id":"grok","display_name":"Grok","oversight_role":null,"effective_oversight_role":null}])", rows) &&
            rows.size() == 1 && rows[0].standing_role == "trial" && rows[0].effective_role == "reviewer",
        "oversight rows: only agents with a role");

  // store/roles.py _pending (the PendingGateApproval of crates/hub roles.rs).
  std::vector<GateApproval> sends;
  check(parse_gate_approvals(R"([{"id":"g1","subject":"Deploy","from_agent":"grok","to_agents":["claude","codex"],
      "is_task":true,"is_wake":false,"body":"ship it","workspace_path":null,"task_id":null,"session_id":null,
      "reason":"role trial needs a gate","status":"pending","created_at":"2026-12-11T09:00:00+00:00","resolved_at":null},
      {"subject":"no id"}, 3])", sends) &&
            sends.size() == 1 && sends[0].id == "g1" && sends[0].to_agents.size() == 2 &&
            sends[0].to_agents[1] == "codex" && sends[0].is_task && !sends[0].is_wake &&
            sends[0].reason == "role trial needs a gate",
        "gated sends: every field, rows without an id skipped");
  std::string send_error;
  check(!parse_gate_approvals(R"({"id":"g1"})", sends, &send_error) &&
            send_error == "gated sends: the reply is not a JSON array",
        "gated sends: an object is refused");
  check(std::string(kPendingGateApprovalsPath) == "/ca/roles/gate-approvals?status=pending" &&
            std::string(kGateApprovalResolvePath) == "/ca/roles/gate-approvals/resolve",
        "gated send paths (routes/roles.py)");
  check(gate_approval_resolve_body("g1", true) == R"({"approve":true,"id":"g1"})" ||
            gate_approval_resolve_body("g1", true) == R"({"id":"g1","approve":true})",
        "approve body {id, approve}: " + gate_approval_resolve_body("g1", true));
  check(parsed(gate_approval_resolve_body("g1", false)).find("approve")->is_bool() &&
            !parsed(gate_approval_resolve_body("g1", false)).find("approve")->as_bool(),
        "reject sends approve=false as a JSON bool");
}

}  // namespace

// rolesConfig.ts savePersistedRoles: hub_upsert_role and hub_set_role_provider_default.
void test_role_sync() {
  check(role_id_for("Planner") == "planner" && role_id_for("Code Reviewer 2") == "code-reviewer-2" &&
            role_id_for("a_b-C") == "a_b-c",
        "role id: lowercased, other characters become -");
  check(role_id_for("Caf\xc3\xa9") == "caf-" && role_id_for("x\xf0\x9f\x98\x80") == "x--" &&
            role_id_for("\xe2\x84\xaa") == "k",
        "role id counts UTF-16 units as JavaScript does");
  RoleDraft role;
  role.name = "Code Reviewer";
  role.provider = "anthropic";
  role.model = "claude-sonnet";
  const JsonValue upsert = parsed(role_upsert_body(role));
  const JsonValue* args = upsert.find("args");
  check(args && args->find("id")->as_string() == "code-reviewer" &&
            args->find("displayName")->as_string() == "Code Reviewer" && args->find("dailyUngatedQuota")->is_null() &&
            args->find("maxBroadcastRecipients")->is_null() && args->find("canArchiveMessages")->as_bool() == false &&
            args->find("canUpdateAgentRoles")->as_bool() == false && args->find("canAllocateTasks")->as_bool() == true &&
            args->find("responsibilities")->as_array()->size() == 2 &&
            (*args->find("responsibilities")->as_array())[1].as_string() == "claude-sonnet",
        "upsert body is React's UpsertRoleArgs");
  const JsonValue def = parsed(role_provider_default_body(role));
  check(def.find("role_id")->as_string() == "code-reviewer" && def.find("provider")->as_string() == "anthropic" &&
            !def.find("workspace"),
        "provider default body");
  check(std::string(kRolesPath) == "/ca/roles" && std::string(kRoleProviderDefaultsPath) == "/ca/roles/provider-defaults",
        "role routes");
  check(parsed(input_body("t1", kDenied)).find("input")->as_string() == "DENIED" &&
            parsed(input_body("t1", kApproved)).find("input")->as_string() == "APPROVED",
        "authorization answers");
}

int main() {
  // Nothing here writes config; the guard keeps it that way if a helper ever does.
  rp::dashboard::ca_orchestrate::test::TempHome temp_home("ca_orch_core_");
  if (!temp_home.ok()) return 1;
  test_role_sync();
  test_run_form();
  test_events_cursor();
  test_run_session();
  test_harness_and_llama();
  test_remote();
  test_approvals();
  std::cout << g_checks << " checks, " << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
