#include "dashboard/core/status_bar_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>

#include "dashboard/screens/jobs/json_lite.hpp"

namespace rp::dashboard {

namespace {

using rp::dashboard::json_lite::Value;

std::string to_lower_ascii(std::string_view s) {
  std::string out;
  out.reserve(s.size());
  for (char c : s) {
    out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
  }
  return out;
}

bool is_running_status(std::string_view status) {
  const std::string s = to_lower_ascii(status);
  return s == "running" || s == "scoring" || s == "stopping";
}

bool is_queued_status(std::string_view status) {
  const std::string s = to_lower_ascii(status);
  return s == "queued" || s == "waiting_gpu" || s == "pending";
}

bool is_active_status(std::string_view status) {
  return is_running_status(status) || is_queued_status(status);
}

bool is_success_status(std::string_view status) {
  const std::string s = to_lower_ascii(status);
  return s == "done" || s == "completed" || s == "succeeded";
}

bool is_failure_status(std::string_view status) {
  const std::string s = to_lower_ascii(status);
  return s == "failed" || s == "error" || s == "cancelled" || s == "crashed";
}

const Value* find_jobs_array(const Value& root) {
  if (const Value* j = root.find("jobs"); j != nullptr && j->is_array()) return j;
  if (const Value* r = root.find("runs"); r != nullptr && r->is_array()) return r;
  return nullptr;
}

}  // namespace

bool parse_gpu_lock_summary(std::string_view json, StatusBarState& state) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) return false;
  state.gpu_holders.clear();
  if (const Value* slots = root.find("slots"); slots != nullptr && slots->is_array()) {
    int total = 0;
    int busy = 0;
    for (const Value& s : slots->arr_val) {
      if (!s.is_object()) continue;
      ++total;
      const bool locked = s.bool_or("busy", false) || s.bool_or("locked", false) ||
                          !s.string_or("holder").empty();
      if (locked) {
        ++busy;
        const std::string h = s.string_or("holder");
        if (!h.empty()) state.gpu_holders.push_back(h);
      }
    }
    state.gpu_total = total;
    state.gpu_busy = busy;
    return true;
  }
  if (root.find("locked") != nullptr || root.find("holder") != nullptr) {
    state.gpu_total = 1;
    const bool locked = root.bool_or("locked", false) || !root.string_or("holder").empty();
    state.gpu_busy = locked ? 1 : 0;
    if (locked && !root.string_or("holder").empty()) {
      state.gpu_holders.push_back(root.string_or("holder"));
    }
    return true;
  }
  return false;
}

bool parse_jobs_summary(std::string_view json, int& running_out, int& queued_out) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) return false;
  const Value* arr = find_jobs_array(root);
  if (arr == nullptr) return false;
  int running = 0;
  int queued = 0;
  for (const Value& item : arr->arr_val) {
    if (!item.is_object()) continue;
    const std::string st = item.string_or("status");
    if (is_running_status(st)) ++running;
    else if (is_queued_status(st)) ++queued;
  }
  running_out = running;
  queued_out = queued;
  return true;
}

bool parse_bus_claims_summary(std::string_view json, StatusBarState& state) {
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) return false;
  int open_count = 0;
  int stale_count = 0;
  bool recognized = false;
  if (const Value* open = root.find("open_claims"); open != nullptr && open->is_array()) {
    open_count = static_cast<int>(open->arr_val.size());
    recognized = true;
    for (const Value& item : open->arr_val) {
      if (item.is_object() && item.bool_or("stale", false)) ++stale_count;
    }
  } else if (const Value* claims = root.find("claims"); claims != nullptr && claims->is_array()) {
    open_count = static_cast<int>(claims->arr_val.size());
    recognized = true;
    for (const Value& item : claims->arr_val) {
      if (item.is_object() && item.bool_or("stale", false)) ++stale_count;
    }
  }
  if (const Value* stale = root.find("stale_claims"); stale != nullptr && stale->is_array()) {
    stale_count = static_cast<int>(stale->arr_val.size());
    recognized = true;
  }
  if (!recognized) return false;
  state.bus_open_claims = open_count;
  state.bus_stale_claims = stale_count;
  return true;
}

std::string format_server_pill(const StatusBarState& state) {
  return state.server_online ? "Server: Online" : "Server: Offline";
}

std::string format_gpu_pill(const StatusBarState& state) {
  if (state.gpu_total <= 0) return "GPU: --";
  return "GPU: " + std::to_string(state.gpu_busy) + "/" + std::to_string(state.gpu_total) + " busy";
}

std::string format_jobs_pill(const StatusBarState& state) {
  if (state.jobs_running == 0 && state.jobs_queued == 0) return "Jobs: Idle";
  std::string out = "Jobs: " + std::to_string(state.jobs_running) + " running";
  if (state.jobs_queued > 0) {
    out += " · " + std::to_string(state.jobs_queued) + " queued";
  }
  return out;
}

std::string format_bus_pill(const StatusBarState& state) {
  std::string out = "Bus: " + std::to_string(state.bus_open_claims) + " open";
  if (state.bus_stale_claims > 0) {
    out += " (" + std::to_string(state.bus_stale_claims) + " stale)";
  }
  return out;
}

std::vector<JobNotification> JobNotificationTracker::ingest_json(
    std::string_view json, const std::string& target_screen) {
  std::vector<JobNotification> out;
  Value root;
  if (!json_lite::parse(json, root) || !root.is_object()) return out;
  const Value* arr = find_jobs_array(root);
  if (arr == nullptr) return out;

  for (const Value& item : arr->arr_val) {
    if (!item.is_object()) continue;
    const std::string id = item.string_or("id");
    const std::string status = to_lower_ascii(item.string_or("status"));
    if (id.empty() || status.empty()) continue;

    std::string name = item.string_or("name");
    if (name.empty()) {
      if (const Value* req = item.find("request"); req != nullptr && req->is_object()) {
        name = req->string_or("name");
      }
    }
    if (name.empty()) name = id.substr(0, std::min<size_t>(8, id.size()));

    auto it = last_status_.find(id);
    if (seeded_ && it != last_status_.end() && it->second != status && is_active_status(it->second)) {
      if (is_success_status(status)) {
        out.push_back({NotificationSeverity::Success, id, "Job finished: " + name,
                       "Completed cleanly (" + status + ")", target_screen});
      } else if (is_failure_status(status)) {
        const std::string err = item.string_or("error");
        out.push_back({NotificationSeverity::Error, id, "Job failed: " + name,
                       err.empty() ? ("Ended with status: " + status) : err, target_screen});
      }
    }
    last_status_[id] = status;
  }
  seeded_ = true;
  return out;
}

void JobNotificationTracker::reset() {
  seeded_ = false;
  last_status_.clear();
}

double clamp_font_scale(double scale) {
  if (!std::isfinite(scale)) return 1.0;
  return std::clamp(scale, kMinFontScale, kMaxFontScale);
}

double step_font_scale(double current, int delta_steps) {
  const double next = current + static_cast<double>(delta_steps) * kFontScaleStep;
  return clamp_font_scale(std::round(next * 100.0) / 100.0);
}

std::string format_font_scale_pct(double scale) {
  const int pct = static_cast<int>(std::llround(clamp_font_scale(scale) * 100.0));
  return std::to_string(pct) + "%";
}

}  // namespace rp::dashboard
