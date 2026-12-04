#include <cmath>
#include <iostream>
#include <string>

#include "dashboard/core/status_bar_model.hpp"
#include "dashboard/core/theme.hpp"

using namespace rp::dashboard;

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

}  // namespace

int main() {
  StatusBarState st;
  check(format_server_pill(st) == "Server: Offline", "offline server pill");
  st.server_online = true;
  check(format_server_pill(st) == "Server: Online", "online server pill");

  check(parse_gpu_lock_summary(
            R"({"slots":[{"index":0,"busy":true,"holder":"deepseek"},{"index":1,"busy":false}]})",
            st),
        "parse multi-slot gpu lock");
  check(st.gpu_total == 2 && st.gpu_busy == 1 && st.gpu_holders.size() == 1 &&
            format_gpu_pill(st) == "GPU: 1/2 busy",
        "gpu pill formats busy/total");

  int running = 0;
  int queued = 0;
  check(parse_jobs_summary(
            R"({"runs":[{"id":"aaa","status":"running"},{"id":"bbb","status":"waiting_gpu"},{"id":"ccc","status":"done"}]})",
            running, queued),
        "parse workbench runs summary");
  st.jobs_running = running;
  st.jobs_queued = queued;
  check(running == 1 && queued == 1 && format_jobs_pill(st) == "Jobs: 1 running · 1 queued",
        "jobs pill formats running + queued");

  check(parse_bus_claims_summary(
            R"({"open_claims":[{"id":"1","stale":false},{"id":"2","stale":true}]})", st),
        "parse bus claims");
  check(st.bus_open_claims == 2 && st.bus_stale_claims == 1 &&
            format_bus_pill(st) == "Bus: 2 open (1 stale)",
        "bus pill formats open + stale");

  // Job notification tracker: first poll seeds without noise; transitions fire once.
  JobNotificationTracker tracker;
  auto first = tracker.ingest_json(
      R"({"runs":[{"id":"old1","name":"old","status":"done"},{"id":"j1","name":"lora_r1","status":"running"},{"id":"j2","name":"alns_1","status":"queued"}]})",
      "jobs");
  check(first.empty(), "initial seed emits no historical notifications");

  auto second = tracker.ingest_json(
      R"({"runs":[{"id":"old1","name":"old","status":"done"},{"id":"j1","name":"lora_r1","status":"done"},{"id":"j2","name":"alns_1","status":"failed","error":"OOM"}]})",
      "jobs");
  check(second.size() == 2, "two terminal transitions emitted");
  check(second[0].severity == NotificationSeverity::Success &&
            second[0].title.find("lora_r1") != std::string::npos,
        "done job emits Success notification");
  check(second[1].severity == NotificationSeverity::Error &&
            second[1].detail == "OOM",
        "failed job emits Error notification with detail");

  auto third = tracker.ingest_json(
      R"({"runs":[{"id":"j1","name":"lora_r1","status":"done"},{"id":"j2","name":"alns_1","status":"failed","error":"OOM"}]})",
      "jobs");
  check(third.empty(), "repeat poll does not double-notify");

  // Font scaling & theme stylesheet overload.
  check(std::fabs(clamp_font_scale(0.5) - kMinFontScale) < 1e-6, "clamp min font scale");
  check(std::fabs(clamp_font_scale(2.5) - kMaxFontScale) < 1e-6, "clamp max font scale");
  check(format_font_scale_pct(step_font_scale(1.0, 2)) == "120%", "step font scale +2 -> 120%");
  check(format_font_scale_pct(step_font_scale(1.0, -1)) == "90%", "step font scale -1 -> 90%");

  const std::string qss_velvet = stylesheet_for_theme("velvet", 1.2);
  const std::string qss_parchment = stylesheet_for_theme("parchment", 1.0);
  check(qss_velvet.find("QFrame#persistentStatusBar") != std::string::npos &&
            qss_velvet.find("QFrame#toastOverlay") != std::string::npos &&
            qss_velvet.find("screen_status_strip") != std::string::npos &&
            qss_parchment.find("#f4ece0") != std::string::npos,
        "theme stylesheet includes status bar, toast, status strip, and parchment palette");

  if (g_failures == 0) {
    std::cout << "status_bar_model_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "status_bar_model_tests: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
