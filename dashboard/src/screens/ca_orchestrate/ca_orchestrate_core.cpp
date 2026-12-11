#include "screens/ca_orchestrate/ca_orchestrate_core.hpp"

#include <algorithm>
#include <cctype>

namespace rp::dashboard::ca_orchestrate {

namespace ov = ca_overview_ops;
using json_util::JsonArray;
using json_util::JsonObject;
using json_util::JsonValue;

namespace {

JsonValue opt_text(const std::string& text) { return text.empty() ? JsonValue(nullptr) : JsonValue(text); }

bool is_blank(const std::string& text) {
  return std::all_of(text.begin(), text.end(), [](unsigned char c) { return std::isspace(c) != 0; });
}

std::string trimmed(const std::string& text) {
  size_t a = 0, b = text.size();
  while (a < b && std::isspace(static_cast<unsigned char>(text[a]))) ++a;
  while (b > a && std::isspace(static_cast<unsigned char>(text[b - 1]))) --b;
  return text.substr(a, b - a);
}

std::string json_text(const std::string& text) { return json_util::json_stringify(JsonValue(text)); }

std::string compact(const JsonValue& value) {
  return value.is_string() ? value.as_string() : json_util::json_stringify(value);
}

}  // namespace

// ---- The run form ----------------------------------------------------------------------

std::vector<RoleDraft> default_roles() {
  auto role = [](const char* name, const char* model) {
    RoleDraft r;
    r.name = name;
    r.provider = "openai";
    r.model = model;
    return r;
  };
  return {role("Planner", "gpt-4o"), role("Developer", "gpt-4o-mini"), role("Reviewer", "gpt-4o")};
}

const std::vector<std::pair<std::string, std::string>>& providers() {
  static const std::vector<std::pair<std::string, std::string>> list = {
      {"openai", "OpenAI"},     {"anthropic", "Anthropic"}, {"claude", "Claude"},
      {"gemini", "Gemini"},     {"google", "Google"},       {"grok", "Grok"},
      {"muse", "Muse"},         {"opencode", "OpenCode"},   {"deepseek", "DeepSeek"},
      {"vibe", "Vibe"},         {"qwen", "Qwen"},           {"kimi", "Kimi"},
      {"chat", "Chat"},         {"codex", "Codex"},         {"github_copilot", "GitHub Copilot"},
  };
  return list;
}

std::string default_mcp_config(const std::string& work_dir) {
  const std::string ws = !work_dir.empty() && work_dir != "./workspace" ? work_dir : ".";
  return std::string("{\n") +
         "  \"mcpServers\": {\n"
         "    \"sequential-thinking\": {\n"
         "      \"command\": \"npx\",\n"
         "      \"args\": [\n"
         "        \"-y\",\n"
         "        \"@modelcontextprotocol/server-sequential-thinking\"\n"
         "      ],\n"
         "      \"env\": {}\n"
         "    },\n"
         "    \"filesystem\": {\n"
         "      \"command\": \"npx\",\n"
         "      \"args\": [\n"
         "        \"-y\",\n"
         "        \"@modelcontextprotocol/server-filesystem\",\n"
         "        " + json_text(ws) + "\n"
         "      ],\n"
         "      \"disabledTools\": [\n"
         "        \"read_file\"\n"
         "      ]\n"
         "    },\n"
         "    \"memory\": {\n"
         "      \"command\": \"npx\",\n"
         "      \"args\": [\n"
         "        \"-y\",\n"
         "        \"@modelcontextprotocol/server-memory\"\n"
         "      ]\n"
         "    }\n"
         "  }\n"
         "}";
}

namespace {

JsonValue model_config(const RoleDraft& role) {
  return JsonValue(JsonObject{
      {"provider", JsonValue(role.provider)},
      {"model", JsonValue(role.model)},
      {"endpoint", opt_text(trimmed(role.endpoint))},
      {"endpoint_state", JsonValue(role.endpoint_state == "disconnected" ? "disconnected" : "connected")},
      {"prompt_file", opt_text(role.prompt_file)},
      {"rule_file", opt_text(role.rule_file)},
      {"workflow_file", opt_text(role.workflow_file)},
      {"skill_file", opt_text(role.skill_file)},
  });
}

JsonArray roles_array(const std::vector<RoleDraft>& roles) {
  JsonArray out;
  for (const RoleDraft& role : roles) {
    out.emplace_back(JsonObject{{"name", JsonValue(role.name)}, {"config", model_config(role)}});
  }
  return out;
}

}  // namespace

std::string roles_to_json(const std::vector<RoleDraft>& roles) {
  return json_util::json_stringify(JsonValue(roles_array(roles)));
}

std::vector<RoleDraft> roles_from_json(const std::string& text) {
  JsonValue value;
  if (!ov::parse_json(text, value) || !value.is_array() || value.as_array()->empty()) {
    return default_roles();
  }
  std::vector<RoleDraft> out;
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    RoleDraft role;
    role.name = ov::str_at(item, "name");
    if (const JsonValue* config = item.find("config"); config && config->is_object()) {
      role.provider = ov::str_at(*config, "provider");
      role.model = ov::str_at(*config, "model");
      role.endpoint = ov::str_at(*config, "endpoint");
      role.endpoint_state =
          ov::str_at(*config, "endpoint_state") == "disconnected" ? "disconnected" : "connected";
      role.prompt_file = ov::str_at(*config, "prompt_file");
      role.rule_file = ov::str_at(*config, "rule_file");
      role.workflow_file = ov::str_at(*config, "workflow_file");
      role.skill_file = ov::str_at(*config, "skill_file");
    }
    out.push_back(std::move(role));
  }
  return out.empty() ? default_roles() : out;
}

std::string role_id_for(const std::string& name) {
  std::string out;
  size_t i = 0;
  while (i < name.size()) {
    const auto byte = static_cast<unsigned char>(name[i]);
    if (byte < 0x80) {
      const char c = static_cast<char>(byte >= 'A' && byte <= 'Z' ? byte + ('a' - 'A') : byte);
      const bool keep = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-';
      out += keep ? c : '-';
      ++i;
      continue;
    }
    // A multi-byte UTF-8 sequence: decode it to count UTF-16 units as JavaScript does.
    const int len = byte >= 0xF0 ? 4 : byte >= 0xE0 ? 3 : byte >= 0xC0 ? 2 : 1;
    uint32_t cp = len == 4 ? (byte & 0x07u) : len == 3 ? (byte & 0x0Fu) : (byte & 0x1Fu);
    for (int k = 1; k < len && i + static_cast<size_t>(k) < name.size(); ++k) {
      cp = (cp << 6) | (static_cast<unsigned char>(name[i + static_cast<size_t>(k)]) & 0x3Fu);
    }
    i += static_cast<size_t>(len);
    if (cp == 0x212A) {  // KELVIN SIGN lowercases to "k"
      out += 'k';
    } else if (cp == 0x0130) {  // "İ" lowercases to "i" + U+0307
      out += "i-";
    } else {
      out += cp >= 0x10000 ? "--" : "-";
    }
  }
  return out;
}

std::string role_upsert_body(const RoleDraft& role) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"args", JsonValue(JsonObject{
                   {"id", JsonValue(role_id_for(role.name))},
                   {"displayName", JsonValue(role.name)},
                   {"dailyUngatedQuota", JsonValue(nullptr)},
                   {"maxBroadcastRecipients", JsonValue(nullptr)},
                   {"canArchiveMessages", JsonValue(false)},
                   {"canUpdateAgentRoles", JsonValue(false)},
                   {"canAllocateTasks", JsonValue(true)},
                   {"responsibilities", JsonValue(JsonArray{JsonValue(role.provider), JsonValue(role.model)})},
               })},
  }));
}

std::string role_provider_default_body(const RoleDraft& role) {
  return json_util::json_stringify(JsonValue(JsonObject{
      {"role_id", JsonValue(role_id_for(role.name))},
      {"provider", JsonValue(role.provider)},
  }));
}

std::string check_run_form(const RunForm& form) {
  if (is_blank(form.task)) return "Write the task for the team first.";
  if (form.roles.empty()) return "Add at least one role.";
  for (size_t i = 0; i < form.roles.size(); ++i) {
    const RoleDraft& role = form.roles[i];
    if (is_blank(role.name)) return "Role " + std::to_string(i + 1) + " needs a name.";
    if (is_blank(role.provider) || is_blank(role.model)) {
      return "Role " + role.name + " needs a provider and a model.";
    }
  }
  if (is_blank(form.work_dir)) return "Set the workspace root first.";
  return {};
}

std::string run_body(const RunForm& form, const std::string& task_id) {
  JsonObject config{
      {"roles", JsonValue(roles_array(form.roles))},
      {"work_dir", JsonValue(trimmed(form.work_dir))},
      {"mcp_config", JsonValue(form.mcp_config)},
  };
  return json_util::json_stringify(JsonValue(JsonObject{
      {"config", JsonValue(std::move(config))},
      {"task", JsonValue(form.task)},
      {"task_id", JsonValue(task_id)},
  }));
}

std::string make_task_id(int64_t epoch_ms, int serial) {
  return "dash-" + std::to_string(epoch_ms) + "-" + std::to_string(serial);
}

bool is_valid_task_id(const std::string& id) {
  if (id.empty()) return false;
  return std::all_of(id.begin(), id.end(), [](unsigned char c) {
    return std::isalnum(c) != 0 || c == '-' || c == '_';
  });
}

std::string cancel_body(const std::string& task_id) {
  return json_util::json_stringify(JsonValue(JsonObject{{"task_id", JsonValue(task_id)}}));
}

std::string input_body(const std::string& task_id, const std::string& text) {
  return json_util::json_stringify(
      JsonValue(JsonObject{{"task_id", JsonValue(task_id)}, {"input", JsonValue(text)}}));
}

std::map<std::string, std::vector<std::string>> parse_models(const std::string& body) {
  std::map<std::string, std::vector<std::string>> out;
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_object()) return out;
  for (const auto& [provider, models] : *value.as_object()) {
    auto& list = out[provider];
    if (!models.is_array()) continue;
    for (const JsonValue& m : *models.as_array()) {
      if (m.is_string()) list.push_back(m.as_string());
    }
  }
  return out;
}

// ---- /ca/events ------------------------------------------------------------------------

std::string events_path(const EventCursor& cursor, int wait_seconds) {
  if (cursor.next < 0) return "/ca/events";
  std::string path = "/ca/events?after=" + std::to_string(cursor.next) +
                     "&wait=" + std::to_string(std::max(0, wait_seconds));
  if (!cursor.boot.empty()) path += "&boot=" + ov::query_value(cursor.boot);
  return path;
}

PollResult apply_events_reply(EventCursor& cursor, const CaReply& reply) {
  PollResult result;
  JsonValue value;
  if (reply.status == 410 && ov::parse_json(reply.body, value) && value.is_object()) {
    cursor.boot = ov::str_at(value, "boot");
    cursor.next = ov::int_at(value, "latest", 0);
    result.outcome = PollOutcome::kReset;
    return result;
  }
  if (!reply.ok()) {
    result.error = ov::describe_failure(reply, "The event stream");
    return result;
  }
  if (!ov::parse_json(reply.body, value) || !value.is_object()) {
    result.error = "The event stream sent a reply that is not JSON";
    return result;
  }
  const std::string boot = ov::str_at(value, "boot");
  const int64_t next = ov::int_at(value, "next", cursor.next < 0 ? 0 : cursor.next);
  if (!cursor.boot.empty() && boot != cursor.boot) {
    cursor = EventCursor{boot, next};
    result.outcome = PollOutcome::kReset;
    return result;
  }
  const bool started = cursor.next >= 0;
  const int64_t after = cursor.next;
  cursor.boot = boot;
  cursor.next = next;
  result.outcome = PollOutcome::kEvents;
  if (!started) return result;  // "start from now" carries no events
  for (const JsonValue& item : ov::array_at(value, "events")) {
    if (!item.is_object()) continue;
    BusEvent event;
    event.seq = ov::int_at(item, "seq");
    if (event.seq <= after) continue;  // already seen (a repeated reply)
    event.topic = ov::str_at(item, "topic");
    if (const JsonValue* payload = item.find("payload")) event.payload = *payload;
    event.at = ov::str_at(item, "at");
    result.events.push_back(std::move(event));
  }
  return result;
}

// ---- One run ---------------------------------------------------------------------------

std::string phase_label(RunPhase phase) {
  switch (phase) {
    case RunPhase::kIdle:
      return "Idle";
    case RunPhase::kRunning:
      return "Running";
    case RunPhase::kCancelling:
      return "Cancelling";
    case RunPhase::kFinished:
      return "Finished";
    case RunPhase::kFailed:
      return "Failed";
    case RunPhase::kCancelled:
      return "Cancelled";
  }
  return "Idle";
}

Tone phase_tone(RunPhase phase) {
  switch (phase) {
    case RunPhase::kRunning:
      return Tone::kOk;
    case RunPhase::kCancelling:
    case RunPhase::kCancelled:
      return Tone::kWarn;
    case RunPhase::kFinished:
      return Tone::kOk;
    case RunPhase::kFailed:
      return Tone::kError;
    case RunPhase::kIdle:
      break;
  }
  return Tone::kMuted;
}

void RunSession::begin(const std::string& task_id, const std::string& task) {
  *this = RunSession();
  phase_ = RunPhase::kRunning;
  task_id_ = task_id;
  task_ = task;
  add_log(0, "System", "started", "Task " + task_id + " sent to control.");
}

void RunSession::add_log(int64_t seq, const std::string& source, const std::string& type,
                         const std::string& content) {
  log_.push_back(LogLine{seq, source, type, content});
  while (log_.size() > kMaxLog) log_.pop_front();
  ++revision_;
}

void RunSession::finish(RunPhase phase) {
  phase_ = phase;
  prompt_ = Prompt();
  ++revision_;
}

void RunSession::on_event(const BusEvent& event) {
  if (task_id_.empty()) return;
  if (event.topic == "task-lifecycle") {
    if (ov::str_at(event.payload, "task_id") != task_id_) return;
    const std::string status = ov::str_at(event.payload, "status");
    const std::string detail = ov::str_at(event.payload, "detail");
    add_log(event.seq, "Lifecycle", status, detail.empty() ? status : status + ": " + detail);
    if (!live()) return;
    if (status == "cancelled") {
      phase_ = RunPhase::kCancelling;
    } else if (status == "finished") {
      finish(RunPhase::kFinished);
    } else if (status == "failed") {
      error_ = detail;
      finish(phase_ == RunPhase::kCancelling ? RunPhase::kCancelled : RunPhase::kFailed);
    }
    return;
  }
  if (!live()) return;
  if (event.topic == "agent-event") {
    const std::string source = ov::str_at(event.payload, "source");
    const std::string type = ov::str_at(event.payload, "event_type");
    const std::string content = ov::str_at(event.payload, "content");
    add_log(event.seq, source, type, content);
    if (type == "question") {
      prompt_ = Prompt{Prompt::Kind::kQuestion, source, {}, content};
    } else if (type == "authorization") {
      JsonValue ask;
      Prompt p{Prompt::Kind::kAuthorization, source, {}, content};
      if (ov::parse_json(content, ask) && ask.is_object()) {
        p.role = ov::str_at(ask, "role");
        p.question = ov::str_at(ask, "question");
      }
      prompt_ = p;
    } else if (type == "input") {
      prompt_ = Prompt();
    }
  } else if (event.topic == "agent-memory-recall") {
    std::string text = compact(event.payload);
    if (text.size() > 300) text = text.substr(0, 300) + "...";
    add_log(event.seq, "Memory", "recall", text);
  }
}

void RunSession::on_run_reply(const CaReply& reply) {
  if (task_id_.empty()) return;
  if (reply.ok()) {
    JsonValue value;
    if (ov::parse_json(reply.body, value)) result_ = ov::str_at(value, "result");
    add_log(0, "System", "finished", "The run ended.");
    finish(RunPhase::kFinished);
    return;
  }
  const std::string server = ov::error_text(reply.body);
  const bool cancelled = phase_ == RunPhase::kCancelling || phase_ == RunPhase::kCancelled ||
                         server == "Task cancelled";
  error_ = reply.status > 0 && reply.status != 403 && !ov::is_unknown_route(reply) && !server.empty()
               ? server
               : ov::describe_failure(reply, "The run");
  add_log(0, "System", cancelled ? "cancelled" : "failed", error_);
  finish(cancelled ? RunPhase::kCancelled : RunPhase::kFailed);
}

void RunSession::on_cancel_sent() {
  if (!live()) return;
  phase_ = RunPhase::kCancelling;
  add_log(0, "System", "cancel", "Cancel sent. A task waiting for input ends at its next input.");
}

void RunSession::on_input_sent() {
  prompt_ = Prompt();
  ++revision_;
}

void LiveTasks::on_event(const BusEvent& event) {
  if (event.topic != "task-lifecycle") return;
  const std::string id = ov::str_at(event.payload, "task_id");
  const std::string status = ov::str_at(event.payload, "status");
  if (id.empty()) return;
  auto it = std::find(ids_.begin(), ids_.end(), id);
  if (status == "started") {
    if (it == ids_.end()) ids_.push_back(id);
  } else if (status == "finished" || status == "failed") {
    if (it != ids_.end()) ids_.erase(it);
  }
}

// ---- Harness sessions ------------------------------------------------------------------

bool parse_harness_sessions(const std::string& body, std::vector<HarnessSession>& out,
                            std::string* error) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) {
    if (error) *error = "harness sessions: the reply is not a JSON array";
    return false;
  }
  out.clear();
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    HarnessSession s;
    s.harness = ov::str_at(item, "harness");
    s.workspace = ov::str_at(item, "workspace");
    s.disk_session_id = ov::str_at(item, "disk_session_id");
    s.mode = ov::str_at(item, "mode");
    s.state = ov::str_at(item, "state");
    s.registered_at = ov::str_at(item, "registered_at");
    if (const auto pid = ov::opt_num_at(item, "managed_pid")) s.managed_pid = static_cast<int64_t>(*pid);
    s.pid_alive = ov::opt_bool_at(item, "pid_alive");
    out.push_back(std::move(s));
  }
  return true;
}

std::vector<HarnessSession> sessions_for(const std::vector<HarnessSession>& rows,
                                         const std::string& workspace) {
  if (workspace.empty()) return rows;
  std::vector<HarnessSession> out;
  for (const auto& row : rows) {
    if (row.workspace == workspace) out.push_back(row);
  }
  return out;
}

const std::vector<std::string>& managed_harnesses() {
  static const std::vector<std::string> list = {"grok", "chat", "claude", "gemini",
                                                "muse", "cursor", "qwen", "kimi"};
  return list;
}

std::string check_managed_start(const std::string& harness, const std::string& workspace,
                                const std::string& disk_id) {
  if (workspace.empty() || workspace[0] != '/') {
    return "Set an absolute Workspace Root before registering a harness.";
  }
  if (harness == "grok") {
    return "Grok delivery needs a real leader session, not a fabricated thread id. "
           "Connect Grok from its leader session instead.";
  }
  static const std::vector<std::string> mints_own = {"claude", "cursor", "gemini", "qwen", "kimi"};
  const bool own = std::find(mints_own.begin(), mints_own.end(), harness) != mints_own.end();
  if (!own && is_blank(disk_id)) {
    if (harness == "muse") return "Start managed needs a real Muse session UUID. Do not invent a placeholder.";
    return "Start managed needs a real " + harness +
           " thread / conversation / disk session id. Do not invent a placeholder.";
  }
  return {};
}

std::string managed_start_body(const std::string& harness, const std::string& workspace,
                               const std::string& disk_id) {
  std::string id = trimmed(disk_id);
  if (id.empty()) id = harness == "claude" ? "channel" : "new-session";
  return json_util::json_stringify(JsonValue(JsonObject{
      {"harness", JsonValue(harness)},
      {"workspace", JsonValue(workspace)},
      {"disk_session_id", JsonValue(id)},
      {"prompt", JsonValue("Coding-Assistants managed session")},
  }));
}

std::string managed_stop_body(const std::string& harness, const std::string& workspace) {
  return json_util::json_stringify(
      JsonValue(JsonObject{{"harness", JsonValue(harness)}, {"workspace", JsonValue(workspace)}}));
}

HarnessOutcome parse_start_outcome(const std::string& body) {
  HarnessOutcome out;
  JsonValue value;
  if (!ov::parse_json(body, value)) return out;
  if (const JsonValue* start = value.find("start"); start && start->is_object()) {
    out.started = ov::str_at(*start, "status") == "started";
    out.detail = ov::str_at(*start, "detail");
  }
  return out;
}

HarnessOutcome parse_stop_outcome(const std::string& body) {
  HarnessOutcome out;
  JsonValue value;
  if (!ov::parse_json(body, value)) return out;
  out.detail = ov::str_at(value, "detail");
  return out;
}

// ---- llama.cpp jobs --------------------------------------------------------------------

bool parse_llama_jobs(const std::string& body, std::vector<LlamaJob>& out, std::string* error) {
  JsonValue value;
  if (!ov::parse_json(body, value) || !value.is_array()) {
    if (error) *error = "llama.cpp jobs: the reply is not a JSON array";
    return false;
  }
  out.clear();
  for (const JsonValue& item : *value.as_array()) {
    if (!item.is_object()) continue;
    LlamaJob job;
    job.session_id = ov::str_at(item, "sessionId", ov::str_at(item, "session_id"));
    job.base_url = ov::str_at(item, "baseUrl", ov::str_at(item, "base_url"));
    if (const auto pid = ov::opt_num_at(item, "pid")) job.pid = static_cast<int64_t>(*pid);
    job.running = ov::bool_at(item, "running");
    auto code = ov::opt_num_at(item, "exitCode");
    if (!code) code = ov::opt_num_at(item, "exit_code");
    if (code) job.exit_code = static_cast<int64_t>(*code);
    job.log = ov::str_at(item, "log");
    out.push_back(std::move(job));
  }
  return true;
}

std::optional<int> parse_port(const std::string& text) {
  const std::string t = trimmed(text);
  if (t.empty() || t.size() > 5) return std::nullopt;
  if (!std::all_of(t.begin(), t.end(), [](unsigned char c) { return std::isdigit(c) != 0; })) {
    return std::nullopt;
  }
  const int port = std::stoi(t);
  if (port < 1 || port > 65535) return std::nullopt;
  return port;
}

std::string llama_stop_body(const std::string& session_id) {
  return json_util::json_stringify(JsonValue(JsonObject{{"session_id", JsonValue(session_id)}}));
}

std::string log_tail(const std::string& log, int lines) {
  if (lines <= 0 || log.empty()) return {};
  size_t end = log.size();
  while (end > 0 && log[end - 1] == '\n') --end;
  size_t pos = end;
  int seen = 0;
  while (pos > 0) {
    if (log[pos - 1] == '\n' && ++seen == lines) break;
    --pos;
  }
  return log.substr(pos, end - pos);
}

}  // namespace rp::dashboard::ca_orchestrate
