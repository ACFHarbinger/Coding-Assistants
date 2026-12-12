#pragma once

// Qt-free core of the "ca-home" screen (plan §5, lane P3): what the CA control
// /health reply says, and the Agents screens still to come. The real screens
// arrive in lanes S1-S5 and replace the planned list one by one.

#include <string>
#include <utility>
#include <vector>

namespace rp::dashboard::agents {

struct PlannedScreen {
  std::string id;       // future screen id, e.g. "ca-chat"
  std::string label;    // nav label
  std::string lane;     // the plan lane that builds it, e.g. "S1"
  std::string replaces; // the React view it replaces
};

// The Agents screens from docs/planning/dashboard-migration.md §5, in nav order.
std::vector<PlannedScreen> planned_screens();

enum class HealthState {
  kUnreachable,  // no HTTP reply (connection refused, timeout)
  kOther,        // an HTTP reply that is not CA control (Rogue Play's control, anything else)
  kCaControl,    // CA control answered
};

struct HealthView {
  HealthState state = HealthState::kUnreachable;
  std::string headline;                                      // one line for the status card
  std::vector<std::pair<std::string, std::string>> fields;  // top-level /health keys, sorted
};

// Describes one GET /health reply. `http_status` is 0 when no reply arrived;
// `transport_error` is then the reason.
HealthView describe_health(int http_status, const std::string& body,
                           const std::string& transport_error);

}  // namespace rp::dashboard::agents
