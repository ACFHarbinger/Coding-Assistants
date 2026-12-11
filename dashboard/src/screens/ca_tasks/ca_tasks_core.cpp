#include "ca_tasks_core.hpp"

#include <algorithm>

#include "screens/ca_tasks/ca_reply.hpp"

namespace rp::dashboard::ca_tasks {

using json_util::JsonObject;
using json_util::JsonValue;
using namespace rp::dashboard::ca_screens;

namespace {

bool parse_root(const std::string& body, JsonValue& out, std::string* error) {
  std::string why;
  if (!json_util::json_parse(body, out, &why)) {
    if (error) *error = "reply is not JSON: " + why;
    return false;
  }
  return true;
}

JsonValue nullable(const std::string& text) {
  return text.empty() ? JsonValue(nullptr) : JsonValue(text);
}

bool contains(const std::vector<std::string>& items, const std::string& item) {
  return std::find(items.begin(), items.end(), item) != items.end();
}

}  // namespace

bool parse_task(const JsonValue& value, TaskRecord& out) {
  if (!value.is_object()) return false;
  out = TaskRecord{};
  out.id = str_field(value, "id");
  if (out.id.empty()) return false;
  out.title = str_field(value, "title");
  out.workspace_path = str_field(value, "workspace_path");
  out.status = str_field(value, "status");
  out.step_index = int_field(value, "step_index");
  out.created_at = str_field(value, "created_at");
  out.updated_at = str_field(value, "updated_at");
  out.open_agents = str_list_field(value, "open_agents");
  out.pending_agents = str_list_field(value, "pending_agents");
  out.max_parallel = int_field(value, "max_parallel");
  out.require_human_approval = bool_field(value, "require_human_approval");
  if (const auto* steps = value.find("steps"); steps && steps->is_array()) {
    for (const auto& step : *steps->as_array()) {
      if (!step.is_object()) continue;
      out.steps.push_back({str_field(step, "agent"), str_field(step, "instruction"),
                           str_field(step, "parallel_group"), str_field(step, "role"),
                           int_field(step, "max_retries")});
    }
  }
  if (const auto* attempts = value.find("attempts"); attempts && attempts->is_object()) {
    for (const auto& [stage, count] : *attempts->as_object()) {
      out.attempts[stage] = count.as_int();
    }
  }
  return true;
}

bool parse_task_list(const std::string& body, std::vector<TaskRecord>& out, std::string* error) {
  out.clear();
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_array()) {
    if (error) *error = "reply is not a list of tasks";
    return false;
  }
  for (const auto& item : *root.as_array()) {
    TaskRecord task;
    if (parse_task(item, task)) out.push_back(std::move(task));
  }
  return true;
}

bool parse_task_body(const std::string& body, TaskRecord& out, std::string* error) {
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!parse_task(root, out)) {
    if (error) *error = "reply is not a task";
    return false;
  }
  return true;
}

bool parse_timeline(const std::string& body, Timeline& out, std::string* error) {
  out = Timeline{};
  JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_object()) {
    if (error) *error = "reply is not a timeline";
    return false;
  }
  out.status = str_field(root, "status");
  out.duration_seconds = int_field(root, "duration_seconds");
  out.is_paused = bool_field(root, "is_paused");
  out.failure_reason = str_field(root, "failure_reason");
  out.involved_agents = str_list_field(root, "involved_agents");
  if (const auto* events = root.find("events"); events && events->is_array()) {
    for (const auto& e : *events->as_array()) {
      if (!e.is_object()) continue;
      out.events.push_back({str_field(e, "id"), str_field(e, "timestamp"),
                            str_field(e, "event_type"), str_field(e, "actor"),
                            str_field(e, "target"), str_field(e, "summary"),
                            str_field(e, "detail"), str_field(e, "status")});
    }
  }
  return true;
}

std::vector<std::string> status_filters() {
  return {"", "pending", "running", "input_required", "auth_required", "done", "failed",
          "cancelled"};
}

std::string status_label(const std::string& status) {
  if (status.empty()) return "All";
  std::string out = status;
  std::replace(out.begin(), out.end(), '_', ' ');
  out[0] = static_cast<char>(std::toupper(static_cast<unsigned char>(out[0])));
  return out;
}

std::string status_tone(const std::string& status) {
  if (status == "done" || status == "running") return "ok";
  if (status == "input_required" || status == "auth_required") return "warn";
  if (status == "failed") return "error";
  return "muted";  // pending, cancelled, unknown
}

bool is_terminal(const std::string& status) {
  return status == "done" || status == "cancelled" || status == "failed";
}

bool is_in_progress(const std::string& status) {
  return status == "running" || status == "input_required" || status == "auth_required";
}

Counts count_tasks(const std::vector<TaskRecord>& tasks) {
  Counts c;
  c.total = static_cast<int>(tasks.size());
  for (const auto& t : tasks) {
    if (!is_terminal(t.status)) ++c.active;
    if (t.status == "input_required" || t.status == "auth_required") ++c.waiting;
    if (t.status == "done") ++c.done;
    if (t.status == "failed") ++c.failed;
    if (t.status == "cancelled") ++c.cancelled;
  }
  return c;
}

std::vector<int> stage_of_steps(const std::vector<TaskStep>& steps) {
  std::vector<int> out;
  int stage = -1;
  std::string group;
  for (const auto& step : steps) {
    const bool blank = step.parallel_group.find_first_not_of(" \t\r\n") == std::string::npos;
    if (stage < 0 || blank || step.parallel_group != group) ++stage;
    group = blank ? std::string() : step.parallel_group;
    out.push_back(stage);
  }
  return out;
}

int stage_count(const std::vector<TaskStep>& steps) {
  const auto stages = stage_of_steps(steps);
  return stages.empty() ? 0 : stages.back() + 1;
}

std::vector<StepView> step_views(const TaskRecord& task) {
  std::vector<StepView> out;
  const auto stages = stage_of_steps(task.steps);
  const bool started = task.status != "pending";
  const bool parallel_open = !task.open_agents.empty() || !task.pending_agents.empty();
  for (size_t i = 0; i < task.steps.size(); ++i) {
    const auto& step = task.steps[i];
    StepView view;
    view.stage = stages[i];
    if (task.status == "done" || view.stage < task.step_index) {
      view.state = "Done";
      view.tone = "ok";
    } else if (view.stage > task.step_index) {
      view.state = task.status == "cancelled" ? "Cancelled" : "Upcoming";
      view.tone = "muted";
    } else if (task.status == "failed") {
      view.state = "Failed";
      view.tone = "error";
    } else if (task.status == "cancelled") {
      view.state = "Cancelled";
      view.tone = "muted";
    } else if (task.status == "auth_required") {
      view.state = "Auth required";
      view.tone = "warn";
    } else if (task.status == "input_required") {
      view.state = "Input required";
      view.tone = "warn";
    } else if (!started) {
      view.state = "Not started";
      view.tone = "muted";
    } else if (contains(task.open_agents, step.agent)) {
      view.state = "Open";
      view.tone = "ok";
    } else if (contains(task.pending_agents, step.agent)) {
      view.state = "Queued";
      view.tone = "warn";
    } else if (parallel_open) {
      view.state = "Done";  // a member of this parallel stage that already finished
      view.tone = "ok";
    } else {
      view.state = "Running";
      view.tone = "ok";
    }
    out.push_back(view);
  }
  return out;
}

std::string stage_text(const TaskRecord& task) {
  const int stages = stage_count(task.steps);
  if (stages == 0) return "No steps";
  const int64_t current = std::clamp<int64_t>(task.step_index, 0, stages - 1);
  return "Stage " + std::to_string(current + 1) + " of " + std::to_string(stages);
}

std::string stage_fraction(const TaskRecord& task) {
  const int stages = stage_count(task.steps);
  if (stages == 0) return "-";
  const int64_t current = std::clamp<int64_t>(task.step_index, 0, stages - 1);
  return std::to_string(current + 1) + "/" + std::to_string(stages);
}

Actions actions_for(const TaskRecord& task) {
  Actions a;
  const bool terminal = is_terminal(task.status);
  const bool interrupted = task.status == "input_required" || task.status == "auth_required";
  a.cancel = !terminal;
  a.retry = is_in_progress(task.status);
  a.complete_member = task.status == "running" && !task.open_agents.empty();
  if (terminal) {
    a.why_not_advance = "task is already " + task.status;
  } else if (interrupted) {
    a.why_not_advance = "approval gates are still unresolved";
  } else if (!task.open_agents.empty()) {
    a.why_not_advance = "parallel stage still open for agents: " + join(task.open_agents);
  } else if (!task.pending_agents.empty()) {
    a.why_not_advance = "parallel stage still has queued agents: " + join(task.pending_agents);
  } else if (task.steps.empty()) {
    a.why_not_advance = "task has no steps";
  } else {
    a.advance = true;
  }
  return a;
}

std::string list_path(const std::string& status_filter) {
  return status_filter.empty() ? "/ca/tasks" : "/ca/tasks?status=" + query_value(status_filter);
}

std::string task_path(const std::string& id) { return "/ca/tasks/" + query_value(id); }

std::string timeline_path(const std::string& id) {
  return "/ca/activity/timeline?task_id=" + query_value(id);
}

std::string advance_body(const std::string& id, const std::string& from, const std::string& note) {
  return json_util::json_stringify(
      JsonValue(JsonObject{{"id", id}, {"from", nullable(from)}, {"note", nullable(note)}}));
}

std::string retry_body(const std::string& id, const std::string& from, const std::string& note) {
  return advance_body(id, from, note);
}

std::string cancel_body(const std::string& id) {
  return json_util::json_stringify(JsonValue(JsonObject{{"id", id}}));
}

std::string complete_member_body(const std::string& id, const std::string& agent,
                                 const std::string& note) {
  return json_util::json_stringify(
      JsonValue(JsonObject{{"id", id}, {"agent", agent}, {"note", nullable(note)}}));
}

}  // namespace rp::dashboard::ca_tasks
