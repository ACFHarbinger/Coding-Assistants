#pragma once

// Qt-free core of the "ca-schedule" screen (plan §5, lane S2; React Orchestrate ->
// Schedule, plus the trigger status from Settings). Reads GET /ca/schedule/tasks,
// GET /ca/schedule/trigger and the replies of POST /ca/schedule/tick and the trigger
// install/remove, and builds the bodies of POST /ca/schedule/tasks and
// POST /ca/schedule/trigger/install. The tick and every trigger route are OVERSEER
// (they can run a gate command or systemctl); the task routes are ANY.

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace rp::dashboard::ca_schedule {

inline constexpr const char* kScreenId = "ca-schedule";

struct ScheduledTask {
  std::string id;
  std::string name;
  std::string instruction;
  std::string target_kind;   // "agent" or "team"
  std::string target_agent;  // agent_id when target_kind is "agent"
  std::string workspace;
  std::string fire_at;
  std::optional<int64_t> repeat_interval_secs;
  int64_t response_timeout_secs = 0;
  std::vector<std::string> gates;  // one line per gate criterion
  std::string gate_combinator;     // "all" or "any"
  std::optional<double> credit_allowance;
  double credit_spent = 0;
  bool stop_on_quota_exhausted = false;
  int64_t max_attempts = 0;
  std::string deadline;
  std::string status;
  std::string created_by;
  std::string created_at;
  std::string updated_at;
  std::string last_fired_at;
  std::string next_fire_at;
  int64_t attempts = 0;
};

struct TriggerStatus {
  bool available = false;
  bool installed = false;
  bool enabled = false;
  bool active = false;
  std::string exec_start;
  std::string detail;
  std::string service_path;
  std::string timer_path;
};

struct TickOutcome {
  std::string id;
  std::string action;
  std::string detail;
};

bool parse_schedule_list(const std::string& body, std::vector<ScheduledTask>& out,
                         std::string* error = nullptr);
bool parse_schedule_task(const std::string& body, ScheduledTask& out, std::string* error = nullptr);
bool parse_trigger(const std::string& body, TriggerStatus& out, std::string* error = nullptr);
bool parse_tick(const std::string& body, std::vector<TickOutcome>& out, std::string* error = nullptr);

std::string target_text(const ScheduledTask& task);  // "agent claude" or "team"
std::string cadence_text(const std::optional<int64_t>& repeat_secs);  // "one-shot", "every 7 d"
std::string status_tone(const std::string& status);  // "ok", "warn", "error" or "muted"
bool can_cancel(const std::string& status);          // scheduled, active or paused
std::string budget_text(const ScheduledTask& task);  // "5 credits, 0 spent" or "no credit limit"

struct ScheduleCounts {
  int total = 0;
  int live = 0;  // scheduled or active
  int paused = 0;
  int completed = 0;
  int ended = 0;  // cancelled or failed
};
ScheduleCounts count_schedule(const std::vector<ScheduledTask>& tasks);

// One line for the trigger card, and its tone.
std::string trigger_headline(const TriggerStatus& status);
std::string trigger_tone(const TriggerStatus& status);
std::string tick_summary(const std::vector<TickOutcome>& outcomes);

struct CreateForm {
  std::string name;
  std::string instruction;
  std::string target_kind = "agent";
  std::string agent_id;
  std::string workspace;
  std::string fire_at;             // RFC 3339
  std::string repeat_minutes;      // "" = one-shot
  std::string max_attempts = "1";
  std::string deadline;            // "" = none
};
// The POST /ca/schedule/tasks body, or "" with `error` set when a field is missing, not a
// whole number, or a 0 the server always refuses (max attempts); the server checks the rest
// and answers with its own message.
std::string create_body(const CreateForm& form, std::string* error);

// The POST /ca/schedule/trigger/install body; "" with `error` for an interval that is not a
// whole number of minutes from 1.
std::string install_body(const std::string& ca_bin, const std::string& interval_minutes,
                         const std::string& workspace, std::string* error);

std::string cancel_path(const std::string& id);

}  // namespace rp::dashboard::ca_schedule
