#pragma once

// Qt-free core of the "ca-tasks" screen (plan §5, lane S2; React Work -> Tasks).
// Reads GET /ca/tasks, GET /ca/tasks/{id} and GET /ca/activity/timeline?task_id=, and
// builds the bodies of POST /ca/tasks/{advance,retry,cancel,complete-member}. Which
// actions are offered follows the store rules (control/src/agents/store/tasks.py,
// tasks_steps.py): terminal tasks take none; advance needs no open or queued parallel
// members; retry needs an in-progress task; complete-member needs a running task with
// open members.

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "core/json/json_util.hpp"

namespace rp::dashboard::ca_tasks {

inline constexpr const char* kScreenId = "ca-tasks";

struct TaskStep {
  std::string agent;
  std::string instruction;
  std::string parallel_group;  // "" when none
  std::string role;            // "" when none
  int64_t max_retries = 0;
};

struct TaskRecord {
  std::string id;
  std::string title;
  std::string workspace_path;  // "" when none
  std::string status;
  int64_t step_index = 0;  // the current stage (parallel steps share one)
  std::vector<TaskStep> steps;
  std::string created_at;
  std::string updated_at;
  std::vector<std::string> open_agents;
  std::vector<std::string> pending_agents;
  int64_t max_parallel = 0;
  bool require_human_approval = false;
  std::map<std::string, int64_t> attempts;  // stage index -> attempts
};

struct TimelineEvent {
  std::string id;
  std::string timestamp;
  std::string event_type;
  std::string actor;
  std::string target;  // "" when none
  std::string summary;
  std::string detail;
  std::string status;
};

struct Timeline {
  std::string status;
  int64_t duration_seconds = 0;
  bool is_paused = false;
  std::string failure_reason;  // "" when none
  std::vector<std::string> involved_agents;
  std::vector<TimelineEvent> events;
};

bool parse_task(const json_util::JsonValue& value, TaskRecord& out);
// A JSON array of tasks; false (with `error`) when the body is not one.
bool parse_task_list(const std::string& body, std::vector<TaskRecord>& out,
                     std::string* error = nullptr);
bool parse_task_body(const std::string& body, TaskRecord& out, std::string* error = nullptr);
bool parse_timeline(const std::string& body, Timeline& out, std::string* error = nullptr);

// Status filter values for GET /ca/tasks?status= ("" = all), in menu order.
std::vector<std::string> status_filters();
std::string status_label(const std::string& status);  // "input_required" -> "Input required"
std::string status_tone(const std::string& status);   // "ok", "warn", "error" or "muted"
bool is_terminal(const std::string& status);
bool is_in_progress(const std::string& status);

struct Counts {
  int total = 0;
  int active = 0;   // not terminal
  int waiting = 0;  // input_required or auth_required
  int done = 0;
  int failed = 0;
  int cancelled = 0;
};
Counts count_tasks(const std::vector<TaskRecord>& tasks);

// Stage of each step: consecutive steps with the same non-blank parallel_group share one.
std::vector<int> stage_of_steps(const std::vector<TaskStep>& steps);
int stage_count(const std::vector<TaskStep>& steps);

struct StepView {
  int stage = 0;
  std::string state;  // "Done", "Running", "Open", "Queued", "Failed", ...
  std::string tone;   // as status_tone
};
std::vector<StepView> step_views(const TaskRecord& task);

// "Stage 2 of 3" (or "No steps"); stage_fraction gives "2/3" (or "-").
std::string stage_text(const TaskRecord& task);
std::string stage_fraction(const TaskRecord& task);

struct Actions {
  bool advance = false;
  bool retry = false;
  bool cancel = false;
  bool complete_member = false;
  std::string why_not_advance;  // the store's refusal, shown as a tooltip
};
Actions actions_for(const TaskRecord& task);

// Paths and bodies. Empty `from` / `note` go out as null (the route's default).
std::string list_path(const std::string& status_filter);
std::string task_path(const std::string& id);
std::string timeline_path(const std::string& id);
std::string advance_body(const std::string& id, const std::string& from, const std::string& note);
std::string retry_body(const std::string& id, const std::string& from, const std::string& note);
std::string cancel_body(const std::string& id);
std::string complete_member_body(const std::string& id, const std::string& agent,
                                 const std::string& note);

}  // namespace rp::dashboard::ca_tasks
