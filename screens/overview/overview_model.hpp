#pragma once

// Qt-free C++17 model for the native Dashboard Overview screen (#222).
// Ports dashboard/src/screens/Overview.tsx against control/src/dashboard/overview.py.

#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard::overview {

enum class BadgeTone {
  Ok,
  Warn,
  Error,
  Accent
};

struct PipelineStep {
  std::string id;
  std::string label;
  std::string state;
  std::string detail;
};

struct JobCounts {
  int pending = 0;
  int ready_for_batch = 0;
  int kept = 0;
  int rejected = 0;

  int total() const { return pending + ready_for_batch + kept + rejected; }
};

struct OverviewData {
  JobCounts jobs;
  int sets = 0;
  int drafts = 0;
  int prompts = 0;
  std::vector<std::string> workflows;
  std::string models_root;
  std::vector<PipelineStep> pipeline;
};

struct QuickJump {
  std::string label;
  std::string route_uri;
};

// Parses GET /overview JSON.
bool parse_overview_json(std::string_view json, OverviewData& out, std::string* error_out = nullptr);

// Classifies a pipeline step state string into its UI badge tone (Overview.tsx parity).
BadgeTone classify_step_badge(std::string_view state);
std::string badge_tone_name(BadgeTone tone);

// Rounded integer percentage of value/total (0 when total <= 0).
int compute_job_pct(int value, int total);

// Canonical quick-jump links rendered on the Overview home strip.
std::vector<QuickJump> default_quick_jumps();

// One-line keyboard cheat sheet shown on the Overview home screen.
std::string home_keyboard_hint();

}  // namespace rp::dashboard::overview
