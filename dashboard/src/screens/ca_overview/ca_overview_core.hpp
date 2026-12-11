#pragma once

// Qt-free core of the "ca-overview" screen (lane S2), which replaces the React
// Work -> Dashboard view (DashboardPanel.tsx: overview, timeline, activity; the Orion
// topology is ca-topology, lane S5). Parsers for the replies of
//   GET /ca/agents, /ca/metrics, /ca/tasks, /ca/messages/counts, /ca/wakes?pending_only=true,
//   GET /ca/activity?agent=&since=&kind=&limit=, GET /ca/activity/timeline?task_id=
// and the view models the widgets draw. Field names are the Rust serde names.

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "screens/ca_overview/ca_common.hpp"

namespace rp::dashboard::ca_overview_ops {

inline constexpr const char* kOverviewScreenId = "ca-overview";

struct AgentRow {  // AgentRecord (hub_list_agents)
  std::string id;
  std::string display_name;
  std::string role;
  std::string oversight_role;  // effective_oversight_role, else oversight_role
  bool team_member = false;
};

struct MetricRow {  // AgentMetrics (hub_list_agent_metrics)
  std::string agent_id;
  int64_t lines_written = 0;
  int64_t tokens_used = 0;
  int64_t tokens_cached = 0;
  int64_t provider_calls = 0;
  int64_t output_chars = 0;
  std::string updated_at;
};

struct TaskRow {  // TaskRecord (hub_list_tasks)
  std::string id;
  std::string title;
  std::string status;
  std::string created_at;
  std::string updated_at;
  std::string workspace_path;
  int64_t step_index = 0;
  size_t step_count = 0;
};

struct SendCounts {  // hub_tagged_send_counts
  int64_t tasks = 0;
  int64_t wakes = 0;
  int64_t goals = 0;
};

// Each parser returns false (and leaves `out` empty) when the body is not the expected shape.
bool parse_agents(const std::string& body, std::vector<AgentRow>& out);
bool parse_metrics(const std::string& body, std::vector<MetricRow>& out);
bool parse_tasks(const std::string& body, std::vector<TaskRow>& out);
bool parse_send_counts(const std::string& body, SendCounts& out);
// The number of entries of a JSON array body (the pending wakes); -1 when not an array.
int64_t count_array(const std::string& body);

// Task status colour, as DashboardPanel.tsx: failed red, completed green, the rest normal;
// cancelled and paused-like states muted.
Tone task_status_tone(const std::string& status);

struct KpiCard {
  std::string title;
  std::string value;
  std::string caption;
};

struct RosterRow {
  std::string agent_id;
  std::string display_name;
  std::string oversight_role;
  bool team_member = false;
  bool has_metrics = false;
  MetricRow metrics;
};

struct OverviewModel {
  std::vector<KpiCard> kpis;                          // provider calls, lines, tokens, cached
  std::vector<std::pair<std::string, int64_t>> collaboration;  // Tasks, Wakes, Goals, ...
  std::vector<std::pair<std::string, int64_t>> task_statuses;  // status -> count, sorted by name
  std::vector<TaskRow> recent_tasks;                  // the five most recently updated
  std::vector<RosterRow> roster;                      // every agent but "human", metrics joined
};

// `pending_wakes` is -1 when unknown (the row is then left out).
OverviewModel build_overview(const std::vector<AgentRow>& agents, const std::vector<MetricRow>& metrics,
                             const std::vector<TaskRow>& tasks, const SendCounts& sends,
                             int64_t pending_wakes);

// ---- activity (ActivityView.tsx) ---------------------------------------------------------

struct ActivityFile {
  std::string path;
  std::string operation;
  std::string status;
  std::string observed_at;
};

struct ActivityCommand {
  std::string raw;
  std::string attribution;
  std::string source;
  std::string observed_at;
};

struct ActivityItem {
  std::string id;
  std::string kind;  // task, work_session, workspace
  std::string title;
  std::string status;
  std::string workspace_path;
  std::string started_at;
  std::string updated_at;
  std::vector<std::string> agents;
  std::vector<ActivityCommand> commands;
  std::vector<ActivityFile> files;
  int64_t message_count = 0;
  int64_t capture_count = 0;
};

bool parse_activity(const std::string& body, std::vector<ActivityItem>& out);

// The time-range presets of ActivityView.tsx: "all", "1h", "24h", "7d", "30d".
std::vector<std::pair<std::string, std::string>> activity_ranges();  // id, label
// The kinds hub_get_activity_view accepts.
std::vector<std::string> activity_kinds();  // all, task, work_session, workspace

// RFC 3339 UTC ("2026-12-11T09:30:00.000Z") of `now_unix - seconds`, for `since`.
std::string rfc3339_utc(int64_t unix_seconds);
// Seconds a range id covers; std::nullopt for "all" or an unknown id.
std::optional<int64_t> range_seconds(const std::string& range_id);

// GET /ca/activity with only the set filters; `agent` "" and `kind` "all" mean no filter.
// `limit` 100 as the React view.
std::string activity_path(const std::string& agent, const std::string& kind,
                          const std::string& range_id, int64_t now_unix, int64_t limit = 100);

// ---- task timeline (TaskTimelineView.tsx) -------------------------------------------------

struct TimelineEvent {
  std::string id;
  std::string event_type;
  std::string actor;
  std::string target;
  std::string summary;
  std::string detail;
  std::string status;
  std::string timestamp;
  std::optional<int64_t> step_index;
};

struct TaskTimeline {
  std::string task_id;
  std::string title;
  std::string status;
  std::string failure_reason;
  bool is_paused = false;
  int64_t duration_seconds = 0;
  std::vector<std::string> involved_agents;
  std::vector<TimelineEvent> events;
};

bool parse_timeline(const std::string& body, TaskTimeline& out);
std::string timeline_path(const std::string& task_id);
// "3h 02m 05s", "4m 10s", "12s".
std::string format_duration(int64_t seconds);
// Timeline event colour: failed/error red, paused/pending warn, completed ok.
Tone timeline_status_tone(const std::string& status);

}  // namespace rp::dashboard::ca_overview_ops
