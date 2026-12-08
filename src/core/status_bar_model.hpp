#pragma once

// Qt-free C++17 model for the persistent dashboard status bar, job completion/failure
// notification tracker, and accessible font scaling (Lane 28).

#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace rp::dashboard {

enum class NotificationSeverity {
  Info = 0,
  Success = 1,
  Error = 2,
};

struct JobNotification {
  NotificationSeverity severity = NotificationSeverity::Info;
  std::string job_id;
  std::string title;
  std::string detail;
  std::string target_screen;  // e.g. "jobs" or "research"
};

struct StatusBarState {
  bool server_online = false;
  std::string server_endpoint;
  int gpu_total = 0;
  int gpu_busy = 0;
  std::vector<std::string> gpu_holders;
  int jobs_running = 0;
  int jobs_queued = 0;
  int bus_open_claims = 0;
  int bus_stale_claims = 0;
};

// Defensive JSON parsers for existing read-only control endpoints (zero back-end changes).
bool parse_gpu_lock_summary(std::string_view json, StatusBarState& state);
bool parse_jobs_summary(std::string_view json, int& running_out, int& queued_out);
bool parse_bus_claims_summary(std::string_view json, StatusBarState& state);

// Concise pill formatters for the persistent status bar.
std::string format_server_pill(const StatusBarState& state);
std::string format_gpu_pill(const StatusBarState& state);
std::string format_jobs_pill(const StatusBarState& state);
std::string format_bus_pill(const StatusBarState& state);

// Tracks job status transitions across polls and emits notifications on completion/failure.
class JobNotificationTracker {
 public:
  // Ingests JSON from /research/runs/jobs or /workbench/runs and returns newly
  // triggered completion/failure notifications. The first call seeds baseline
  // states without emitting historical notifications.
  std::vector<JobNotification> ingest_json(std::string_view json,
                                           const std::string& target_screen = "jobs");
  void reset();
  size_t tracked_count() const { return last_status_.size(); }

 private:
  bool seeded_ = false;
  std::map<std::string, std::string> last_status_;
};

// Accessible UI font scaling helpers ([0.85 .. 1.50], step 0.10).
constexpr double kMinFontScale = 0.85;
constexpr double kMaxFontScale = 1.50;
constexpr double kFontScaleStep = 0.10;

double clamp_font_scale(double scale);
double step_font_scale(double current, int delta_steps);
std::string format_font_scale_pct(double scale);

}  // namespace rp::dashboard
