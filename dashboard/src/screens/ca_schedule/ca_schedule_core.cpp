#include "ca_schedule_core.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <sstream>

#include "core/json/json_util.hpp"
#include "screens/ca_tasks/ca_reply.hpp"

namespace rp::dashboard::ca_schedule {

using json_util::JsonObject;
using json_util::JsonValue;
using namespace rp::dashboard::ca_work;

namespace {

std::string trimmed(const std::string& s) {
  const auto b = s.find_first_not_of(" \t\r\n");
  if (b == std::string::npos) return {};
  const auto e = s.find_last_not_of(" \t\r\n");
  return s.substr(b, e - b + 1);
}

// A whole number 0..u32 max, or nullopt.
std::optional<int64_t> whole(const std::string& raw) {
  const std::string text = trimmed(raw);
  if (text.empty() || text.size() > 10 ||
      !std::all_of(text.begin(), text.end(), [](unsigned char c) { return std::isdigit(c) != 0; })) {
    return std::nullopt;
  }
  const int64_t value = std::stoll(text);
  if (value > 4294967295LL) return std::nullopt;
  return value;
}

std::string number_text(double value) {
  std::ostringstream out;
  out << value;
  return out.str();
}

std::string gate_line(const JsonValue& gate) {
  const std::string kind = str_field(gate, "kind");
  if (kind == "min_tokens_written") {
    return "at least " + std::to_string(int_field(gate, "min_tokens")) + " tokens written";
  }
  if (kind == "max_lines_per_file") {
    return "files at most " + std::to_string(int_field(gate, "max_lines")) + " lines (" +
           join(str_list_field(gate, "globs"), ", ", "all files") + ")";
  }
  if (kind == "command") {
    std::string cmd = str_field(gate, "program");
    for (const auto& a : str_list_field(gate, "args")) cmd += " " + a;
    const auto* check = gate.find("check");
    std::string rule = "exits 0";
    if (check && check->is_object()) {
      if (const auto* at_most = check->find("at_most")) {
        rule = "prints at most " + std::to_string(int_field(*at_most, "max"));
      }
    }
    return "command `" + cmd + "` " + rule;
  }
  return kind.empty() ? "unknown gate" : kind;
}

bool parse_task_value(const JsonValue& v, ScheduledTask& t) {
  if (!v.is_object()) return false;
  t = ScheduledTask{};
  t.id = str_field(v, "id");
  if (t.id.empty()) return false;
  t.name = str_field(v, "name");
  t.instruction = str_field(v, "instruction");
  if (const auto* target = v.find("target"); target && target->is_object()) {
    t.target_kind = str_field(*target, "kind");
    t.target_agent = str_field(*target, "agent_id");
  }
  t.workspace = str_field(v, "workspace");
  t.fire_at = str_field(v, "fire_at");
  t.repeat_interval_secs = opt_int_field(v, "repeat_interval_secs");
  t.response_timeout_secs = int_field(v, "response_timeout_secs");
  if (const auto* gates = v.find("gate_criteria"); gates && gates->is_array()) {
    for (const auto& g : *gates->as_array()) t.gates.push_back(gate_line(g));
  }
  t.gate_combinator = str_field(v, "gate_combinator");
  if (const auto* budget = v.find("budget"); budget && budget->is_object()) {
    t.credit_allowance = opt_num_field(*budget, "credit_allowance");
    t.credit_spent = opt_num_field(*budget, "credit_spent").value_or(0);
    t.stop_on_quota_exhausted = bool_field(*budget, "stop_on_quota_exhausted");
  }
  t.max_attempts = int_field(v, "max_attempts");
  t.deadline = str_field(v, "deadline");
  t.status = str_field(v, "status");
  t.created_by = str_field(v, "created_by");
  t.created_at = str_field(v, "created_at");
  t.updated_at = str_field(v, "updated_at");
  t.last_fired_at = str_field(v, "last_fired_at");
  t.next_fire_at = str_field(v, "next_fire_at");
  t.attempts = int_field(v, "attempts");
  return true;
}

bool parse_root(const std::string& body, JsonValue& out, std::string* error) {
  std::string why;
  if (!json_util::json_parse(body, out, &why)) {
    if (error) *error = "reply is not JSON: " + why;
    return false;
  }
  return true;
}

}  // namespace

bool parse_schedule_list(const std::string& body, std::vector<ScheduledTask>& out, std::string* error) {
  out.clear();
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_array()) {
    if (error) *error = "reply is not a list of scheduled tasks";
    return false;
  }
  for (const auto& item : *root.as_array()) {
    ScheduledTask t;
    if (parse_task_value(item, t)) out.push_back(std::move(t));
  }
  return true;
}

bool parse_schedule_task(const std::string& body, ScheduledTask& out, std::string* error) {
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!parse_task_value(root, out)) {
    if (error) *error = "reply is not a scheduled task";
    return false;
  }
  return true;
}

bool parse_trigger(const std::string& body, TriggerStatus& out, std::string* error) {
  out = TriggerStatus{};
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_object() || !root.find("installed")) {
    if (error) *error = "reply is not a trigger status";
    return false;
  }
  out.available = bool_field(root, "available");
  out.installed = bool_field(root, "installed");
  out.enabled = bool_field(root, "enabled");
  out.active = bool_field(root, "active");
  out.exec_start = str_field(root, "exec_start");
  out.detail = str_field(root, "detail");
  out.service_path = str_field(root, "service_path");
  out.timer_path = str_field(root, "timer_path");
  return true;
}

bool parse_tick(const std::string& body, std::vector<TickOutcome>& out, std::string* error) {
  out.clear();
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  const auto* outcomes = root.is_object() ? root.find("outcomes") : nullptr;
  if (!outcomes || !outcomes->is_array()) {
    if (error) *error = "reply is not a tick summary";
    return false;
  }
  for (const auto& o : *outcomes->as_array()) {
    out.push_back({str_field(o, "id"), str_field(o, "action"), str_field(o, "detail")});
  }
  return true;
}

std::string target_text(const ScheduledTask& task) {
  if (task.target_kind == "agent") return "agent " + task.target_agent;
  return task.target_kind.empty() ? "?" : task.target_kind;
}

std::string cadence_text(const std::optional<int64_t>& repeat_secs) {
  if (!repeat_secs || *repeat_secs <= 0) return "one-shot";
  const int64_t s = *repeat_secs;
  if (s % 86400 == 0) return "every " + std::to_string(s / 86400) + " d";
  if (s % 3600 == 0) return "every " + std::to_string(s / 3600) + " h";
  if (s % 60 == 0) return "every " + std::to_string(s / 60) + " min";
  return "every " + std::to_string(s) + " s";
}

std::string status_tone(const std::string& status) {
  if (status == "scheduled" || status == "active" || status == "completed") return "ok";
  if (status == "paused") return "warn";
  if (status == "failed") return "error";
  return "muted";
}

bool can_cancel(const std::string& status) {
  return status == "scheduled" || status == "active" || status == "paused";
}

std::string budget_text(const ScheduledTask& task) {
  std::string out = task.credit_allowance
                        ? number_text(*task.credit_allowance) + " credits, " +
                              number_text(task.credit_spent) + " spent"
                        : "no credit limit";
  if (task.stop_on_quota_exhausted) out += ", stops when the quota runs out";
  return out;
}

ScheduleCounts count_schedule(const std::vector<ScheduledTask>& tasks) {
  ScheduleCounts c;
  c.total = static_cast<int>(tasks.size());
  for (const auto& t : tasks) {
    if (t.status == "scheduled" || t.status == "active") ++c.live;
    if (t.status == "paused") ++c.paused;
    if (t.status == "completed") ++c.completed;
    if (t.status == "cancelled" || t.status == "failed") ++c.ended;
  }
  return c;
}

std::string trigger_headline(const TriggerStatus& s) {
  if (!s.available) {
    return s.installed ? "Installed, but the systemd user manager is unavailable"
                       : "systemd user manager is unavailable";
  }
  if (!s.installed) return "Not installed";
  if (s.active && s.enabled) return "Installed, enabled and active";
  if (s.enabled) return "Installed and enabled, timer not active";
  return "Installed, timer not enabled";
}

std::string trigger_tone(const TriggerStatus& s) {
  if (s.available && s.installed && s.active) return "ok";
  if (!s.available) return "error";
  return s.installed ? "warn" : "muted";
}

std::string tick_summary(const std::vector<TickOutcome>& outcomes) {
  if (outcomes.empty()) return "Tick ran: nothing was due.";
  std::string out = "Tick ran: " + std::to_string(outcomes.size()) + " outcome" +
                    (outcomes.size() == 1 ? "" : "s");
  for (const auto& o : outcomes) {
    out += "; " + o.id.substr(0, 8) + " " + o.action + (o.detail.empty() ? "" : " (" + o.detail + ")");
  }
  return out + ".";
}

std::string create_body(const CreateForm& form, std::string* error) {
  auto fail = [&](const std::string& why) {
    if (error) *error = why;
    return std::string();
  };
  if (error) error->clear();
  if (trimmed(form.name).empty()) return fail("A scheduled goal needs a name.");
  if (trimmed(form.instruction).empty()) return fail("A scheduled goal needs an instruction.");
  if (trimmed(form.fire_at).empty()) return fail("Fire at needs an RFC 3339 time.");
  JsonObject target{{"kind", form.target_kind}};
  if (form.target_kind == "agent") {
    if (trimmed(form.agent_id).empty()) return fail("Name the agent the goal is for.");
    target["agent_id"] = trimmed(form.agent_id);
  }
  const auto attempts = whole(form.max_attempts);
  if (!attempts) return fail("Max attempts must be a whole number.");
  // HubStore::create_scheduled_task refuses 0: max_attempts is a mandatory stop condition.
  if (*attempts == 0) return fail("Max attempts must be at least 1.");
  JsonObject args{{"name", trimmed(form.name)},
                  {"instruction", trimmed(form.instruction)},
                  {"target", JsonValue(target)},
                  {"workspace", trimmed(form.workspace)},
                  {"fire_at", trimmed(form.fire_at)},
                  {"max_attempts", *attempts}};
  if (!trimmed(form.repeat_minutes).empty()) {
    const auto minutes = whole(form.repeat_minutes);
    if (!minutes || *minutes == 0) return fail("Repeat must be a whole number of minutes, or empty.");
    args["repeat_interval_secs"] = *minutes * 60;
  }
  if (!trimmed(form.deadline).empty()) args["deadline"] = trimmed(form.deadline);
  return json_util::json_stringify(
      JsonValue(JsonObject{{"args", JsonValue(args)}, {"caller_agent_id", nullptr}}));
}

std::string install_body(const std::string& ca_bin, const std::string& interval_minutes,
                         const std::string& workspace, std::string* error) {
  if (error) error->clear();
  const auto minutes = whole(interval_minutes);
  if (!minutes) {
    if (error) *error = "The trigger interval must be a whole number of minutes.";
    return {};
  }
  if (*minutes == 0) {  // schedule_trigger::lifecycle refuses 0 ("must be at least 1")
    if (error) *error = "The trigger interval must be at least 1 minute.";
    return {};
  }
  const std::string bin = trimmed(ca_bin);
  return json_util::json_stringify(JsonValue(
      JsonObject{{"ca_bin", bin.empty() ? JsonValue(nullptr) : JsonValue(bin)},
                 {"interval_minutes", *minutes},
                 {"workspace", trimmed(workspace)}}));
}

std::string cancel_path(const std::string& id) {
  return "/ca/schedule/tasks/" + query_value(id) + "/cancel";
}

}  // namespace rp::dashboard::ca_schedule
