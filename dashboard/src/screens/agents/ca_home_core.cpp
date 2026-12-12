#include "ca_home_core.hpp"

#include "core/ca_control.hpp"
#include "core/json/json_util.hpp"

namespace rp::dashboard::agents {

std::vector<PlannedScreen> planned_screens() {
  return {
      {"ca-chat", "Chat", "S1", "Chat & Memory: Chat"},
      {"ca-memory", "Memory", "S1", "Chat & Memory: Memory"},
      {"ca-journal", "Journal", "S1", "Chat & Memory: Journal"},
      {"ca-overview", "Overview", "S2", "Work: Dashboard (overview, timeline, activity)"},
      {"ca-tasks", "Tasks", "S2", "Work: Tasks"},
      {"ca-board", "Board", "S2", "Work: Board and Branches"},
      {"ca-ops", "Operations", "S2", "Operations: System, Usage, Tools, Wakes, Scorecard"},
      {"ca-schedule", "Schedule", "S2", "Orchestrate: Schedule"},
      {"ca-channels", "Channels", "S2", "Orchestrate: Channels"},
      {"ca-orchestrate", "Orchestrate", "S3", "Orchestrate: Setup & Config, Remote, approvals"},
      {"ca-settings", "Settings", "S3", "Settings window (11 tabs)"},
      {"ca-terminals", "Terminals", "S4", "Orchestrate: Terminal Grid, llama.cpp form, browser pane"},
      {"ca-topology", "Topology", "S5", "Work: Dashboard: Orion topology, 3D"},
  };
}

HealthView describe_health(int http_status, const std::string& body,
                           const std::string& transport_error) {
  HealthView view;
  if (http_status <= 0) {
    view.state = HealthState::kUnreachable;
    view.headline = "CA control is not reachable" +
                    (transport_error.empty() ? std::string() : " (" + transport_error + ")");
    return view;
  }

  json_util::JsonValue value;
  if (json_util::json_parse(body, value) && value.is_object()) {
    for (const auto& [key, field] : *value.as_object()) {  // std::map: sorted by key
      view.fields.emplace_back(key, field.is_string() ? field.as_string()
                                                      : json_util::json_stringify(field));
    }
  }

  if (http_status == 200 && ca::is_control_health(body)) {
    view.state = HealthState::kCaControl;
    view.headline = "CA control is online";
    return view;
  }
  view.state = HealthState::kOther;
  view.headline = "Something other than CA control answered (HTTP " +
                  std::to_string(http_status) + ")";
  return view;
}

}  // namespace rp::dashboard::agents
