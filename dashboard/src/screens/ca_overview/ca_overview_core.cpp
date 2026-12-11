#include "ca_overview_core.hpp"

#include <algorithm>
#include <cstdio>
#include <ctime>

namespace rp::dashboard::ca_overview_ops {

using json_util::JsonValue;

namespace {

// The array a list route returns, or nullptr.
const json_util::JsonArray* body_array(const std::string& body, JsonValue& holder) {
  if (!parse_json(body, holder)) return nullptr;
  return holder.as_array();
}

}  // namespace

bool parse_agents(const std::string& body, std::vector<AgentRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& row : *rows) {
    if (!row.is_object()) continue;
    AgentRow agent;
    agent.id = str_at(row, "id");
    agent.display_name = str_at(row, "display_name", agent.id);
    agent.role = str_at(row, "role");
    agent.oversight_role = str_at(row, "effective_oversight_role", str_at(row, "oversight_role"));
    agent.team_member = bool_at(row, "team_member");
    if (!agent.id.empty()) out.push_back(std::move(agent));
  }
  return true;
}

bool parse_metrics(const std::string& body, std::vector<MetricRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& row : *rows) {
    if (!row.is_object()) continue;
    MetricRow m;
    m.agent_id = str_at(row, "agent_id");
    m.lines_written = int_at(row, "lines_written");
    m.tokens_used = int_at(row, "tokens_used");
    m.tokens_cached = int_at(row, "tokens_cached");
    m.provider_calls = int_at(row, "provider_calls");
    m.output_chars = int_at(row, "output_chars");
    m.updated_at = str_at(row, "updated_at");
    out.push_back(std::move(m));
  }
  return true;
}

bool parse_tasks(const std::string& body, std::vector<TaskRow>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& row : *rows) {
    if (!row.is_object()) continue;
    TaskRow t;
    t.id = str_at(row, "id");
    t.title = str_at(row, "title");
    t.status = str_at(row, "status");
    t.created_at = str_at(row, "created_at");
    t.updated_at = str_at(row, "updated_at");
    t.workspace_path = str_at(row, "workspace_path");
    t.step_index = int_at(row, "step_index");
    t.step_count = array_at(row, "steps").size();
    out.push_back(std::move(t));
  }
  return true;
}

bool parse_send_counts(const std::string& body, SendCounts& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  out.tasks = int_at(root, "tasks");
  out.wakes = int_at(root, "wakes");
  out.goals = int_at(root, "goals");
  return true;
}

int64_t count_array(const std::string& body) {
  JsonValue root;
  const auto* rows = body_array(body, root);
  return rows ? static_cast<int64_t>(rows->size()) : -1;
}

Tone task_status_tone(const std::string& status) {
  if (status == "failed") return Tone::kError;
  if (status == "completed") return Tone::kOk;
  if (status == "input_required") return Tone::kWarn;
  if (status == "cancelled") return Tone::kMuted;
  return Tone::kNormal;
}

OverviewModel build_overview(const std::vector<AgentRow>& agents, const std::vector<MetricRow>& metrics,
                             const std::vector<TaskRow>& tasks, const SendCounts& sends,
                             int64_t pending_wakes) {
  OverviewModel model;
  int64_t calls = 0, lines = 0, tokens = 0, cached = 0;
  for (const auto& m : metrics) {
    calls += m.provider_calls;
    lines += m.lines_written;
    tokens += m.tokens_used;
    cached += m.tokens_cached;
  }
  // DashboardPanel.tsx's four KPI cards.
  model.kpis = {
      {"Provider calls", group_digits(calls), "Model inference calls (measured)"},
      {"Lines written", group_digits(lines), "Cumulative source lines (measured)"},
      {"Tokens used", group_digits(tokens), "Whitespace estimates (estimated)"},
      {"Cached tokens", group_digits(cached), "Provider cached prompt tokens (measured)"},
  };

  model.collaboration = {{"Tasks", sends.tasks}, {"Wakes", sends.wakes}, {"Goals", sends.goals},
                         {"Workflow tasks", static_cast<int64_t>(tasks.size())}};
  if (pending_wakes >= 0) model.collaboration.emplace_back("Pending wakes", pending_wakes);

  std::map<std::string, int64_t> statuses;
  for (const auto& t : tasks) ++statuses[t.status.empty() ? "unknown" : t.status];
  model.task_statuses.assign(statuses.begin(), statuses.end());

  // /ca/tasks is already newest first (ORDER BY updated_at DESC); keep that order.
  for (size_t i = 0; i < tasks.size() && i < 5; ++i) model.recent_tasks.push_back(tasks[i]);

  for (const auto& agent : agents) {
    if (agent.id == "human") continue;
    RosterRow row;
    row.agent_id = agent.id;
    row.display_name = agent.display_name;
    row.oversight_role = agent.oversight_role;
    row.team_member = agent.team_member;
    for (const auto& m : metrics) {
      if (m.agent_id == agent.id) {
        row.has_metrics = true;
        row.metrics = m;
        break;
      }
    }
    model.roster.push_back(std::move(row));
  }
  return model;
}

// ---- activity ------------------------------------------------------------------------------

bool parse_activity(const std::string& body, std::vector<ActivityItem>& out) {
  out.clear();
  JsonValue root;
  const auto* rows = body_array(body, root);
  if (!rows) return false;
  for (const auto& row : *rows) {
    if (!row.is_object()) continue;
    ActivityItem item;
    item.id = str_at(row, "id");
    item.kind = str_at(row, "kind");
    item.title = str_at(row, "title");
    item.status = str_at(row, "status");
    item.workspace_path = str_at(row, "workspace_path");
    item.started_at = str_at(row, "started_at");
    item.updated_at = str_at(row, "updated_at");
    item.agents = strings_at(row, "agents");
    item.message_count = int_at(row, "message_count");
    item.capture_count = int_at(row, "capture_count");
    for (const auto& f : array_at(row, "files")) {
      if (!f.is_object()) continue;
      item.files.push_back({str_at(f, "path"), str_at(f, "operation"), str_at(f, "status"),
                            str_at(f, "observed_at")});
    }
    for (const auto& c : array_at(row, "commands")) {
      if (!c.is_object()) continue;
      ActivityCommand cmd;
      cmd.raw = str_at(c, "raw");
      if (cmd.raw.empty()) {
        for (const auto& part : strings_at(c, "cmdline")) cmd.raw += (cmd.raw.empty() ? "" : " ") + part;
      }
      cmd.attribution = str_at(c, "attribution");
      cmd.source = str_at(c, "source");
      cmd.observed_at = str_at(c, "observed_at");
      item.commands.push_back(std::move(cmd));
    }
    out.push_back(std::move(item));
  }
  return true;
}

std::vector<std::pair<std::string, std::string>> activity_ranges() {
  return {{"all", "All time"}, {"1h", "Last hour"}, {"24h", "Last 24 hours"},
          {"7d", "Last 7 days"}, {"30d", "Last 30 days"}};
}

std::vector<std::string> activity_kinds() { return {"all", "task", "work_session", "workspace"}; }

std::optional<int64_t> range_seconds(const std::string& range_id) {
  if (range_id == "1h") return 3600;
  if (range_id == "24h") return 24 * 3600;
  if (range_id == "7d") return 7 * 24 * 3600;
  if (range_id == "30d") return 30 * 24 * 3600;
  return std::nullopt;
}

std::string rfc3339_utc(int64_t unix_seconds) {
  const std::time_t t = static_cast<std::time_t>(unix_seconds);
  std::tm tm{};
  gmtime_r(&t, &tm);
  char buf[64];
  std::snprintf(buf, sizeof(buf), "%04d-%02d-%02dT%02d:%02d:%02d.000Z", tm.tm_year + 1900,
                tm.tm_mon + 1, tm.tm_mday, tm.tm_hour, tm.tm_min, tm.tm_sec);
  return buf;
}

std::string activity_path(const std::string& agent, const std::string& kind,
                          const std::string& range_id, int64_t now_unix, int64_t limit) {
  std::string path = "/ca/activity?limit=" + std::to_string(limit < 0 ? 0 : limit);
  if (!agent.empty()) path += "&agent=" + query_value(agent);
  if (!kind.empty() && kind != "all") path += "&kind=" + query_value(kind);
  if (const auto span = range_seconds(range_id)) {
    path += "&since=" + query_value(rfc3339_utc(now_unix - *span));
  }
  return path;
}

// ---- timeline ------------------------------------------------------------------------------

bool parse_timeline(const std::string& body, TaskTimeline& out) {
  out = {};
  JsonValue root;
  if (!parse_json(body, root) || !root.is_object()) return false;
  if (const auto* task = root.find("task"); task && task->is_object()) {
    out.task_id = str_at(*task, "id");
    out.title = str_at(*task, "title");
  }
  out.status = str_at(root, "status");
  out.failure_reason = str_at(root, "failure_reason");
  out.is_paused = bool_at(root, "is_paused");
  out.duration_seconds = int_at(root, "duration_seconds");
  out.involved_agents = strings_at(root, "involved_agents");
  for (const auto& e : array_at(root, "events")) {
    if (!e.is_object()) continue;
    TimelineEvent ev;
    ev.id = str_at(e, "id");
    ev.event_type = str_at(e, "event_type");
    ev.actor = str_at(e, "actor");
    ev.target = str_at(e, "target");
    ev.summary = str_at(e, "summary");
    ev.detail = str_at(e, "detail");
    ev.status = str_at(e, "status");
    ev.timestamp = str_at(e, "timestamp");
    if (const auto step = opt_num_at(e, "step_index")) ev.step_index = static_cast<int64_t>(*step);
    if (out.task_id.empty()) out.task_id = str_at(e, "task_id");
    out.events.push_back(std::move(ev));
  }
  return true;
}

std::string timeline_path(const std::string& task_id) {
  return "/ca/activity/timeline?task_id=" + query_value(task_id);
}

std::string format_duration(int64_t seconds) {
  if (seconds < 0) seconds = 0;
  const int64_t h = seconds / 3600, m = (seconds % 3600) / 60, s = seconds % 60;
  char buf[48];
  if (h > 0) {
    std::snprintf(buf, sizeof(buf), "%lldh %02lldm %02llds", static_cast<long long>(h),
                  static_cast<long long>(m), static_cast<long long>(s));
  } else if (m > 0) {
    std::snprintf(buf, sizeof(buf), "%lldm %02llds", static_cast<long long>(m), static_cast<long long>(s));
  } else {
    std::snprintf(buf, sizeof(buf), "%llds", static_cast<long long>(s));
  }
  return buf;
}

Tone timeline_status_tone(const std::string& status) {
  if (status == "failed" || status == "error") return Tone::kError;
  if (status == "paused" || status == "pending") return Tone::kWarn;
  if (status == "completed") return Tone::kOk;
  return Tone::kNormal;
}

}  // namespace rp::dashboard::ca_overview_ops
