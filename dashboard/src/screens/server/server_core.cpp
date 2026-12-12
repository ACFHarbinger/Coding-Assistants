#include "server_core.hpp"

namespace rp::dashboard::server {

ServerFormState load_server_form(const rp::dashboard::SettingsStore* settings) {
  ServerFormState form;
  if (!settings) return form;
  form.options.host = settings->get_string(kKeyHost, form.options.host);
  form.options.port = settings->get_int(kKeyPort, form.options.port);
  form.options.cpu_job_cap = settings->get_int(kKeyCpuJobCap, form.options.cpu_job_cap);
  form.options.session_kind = settings->get_string(kKeySessionKind, form.options.session_kind);
  form.auto_start = settings->get_bool(kKeyAutoStart, false);
  if (!validate_server_form(form).empty()) {
    // Persisted garbage (hand-edited file, old version): fall back to defaults.
    form = ServerFormState{};
  }
  return form;
}

void save_server_form(rp::dashboard::SettingsStore* settings, const ServerFormState& form) {
  if (!settings) return;
  settings->set_string(kKeyHost, form.options.host);
  settings->set_int(kKeyPort, form.options.port);
  settings->set_int(kKeyCpuJobCap, form.options.cpu_job_cap);
  settings->set_string(kKeySessionKind, form.options.session_kind);
  settings->set_bool(kKeyAutoStart, form.auto_start);
  settings->save();
}

std::string validate_server_form(const ServerFormState& form) {
  return rp::dashboard::validate_server_launch_options(form.options);
}

std::string host_warning_text(const std::string& form_host, const std::string& pinned_api_host) {
  std::string warning = rp::dashboard::non_loopback_warning(form_host);
  if (warning.empty() && !pinned_api_host.empty() &&
      !rp::dashboard::is_loopback_host(pinned_api_host)) {
    warning = "Not loopback: CA_CONTROL_URL (ROGUE_PLAY_CONTROL_URL) points this dashboard at " + pinned_api_host +
              ". Bearer tokens travel over plain HTTP (no TLS yet); use this only on a "
              "network you trust. That server must list " + pinned_api_host +
              " in its allowed_hosts unless it is bound to that address.";
  }
  return warning;
}

std::string format_uptime(long long seconds) {
  if (seconds < 0) return "\xE2\x80\x94";  // em dash: unknown / external
  const long long days = seconds / 86400;
  const long long hours = (seconds % 86400) / 3600;
  const long long minutes = (seconds % 3600) / 60;
  const long long secs = seconds % 60;
  auto two = [](long long v) {
    std::string s = std::to_string(v);
    return s.size() < 2 ? "0" + s : s;
  };
  if (days > 0) {
    return std::to_string(days) + "d " + std::to_string(hours) + "h " + two(minutes) + "m";
  }
  if (hours > 0) {
    return std::to_string(hours) + "h " + two(minutes) + "m " + two(secs) + "s";
  }
  if (minutes > 0) {
    return std::to_string(minutes) + "m " + two(secs) + "s";
  }
  return std::to_string(secs) + "s";
}

const char* run_state_label(RunState state) {
  switch (state) {
    case RunState::kStopped: return "Stopped";
    case RunState::kStarting: return "Starting...";
    case RunState::kRunningOwned: return "Running (started by this dashboard)";
    case RunState::kRunningAttached: return "Running (external server, attached)";
    case RunState::kCrashed: return "Crashed";
    case RunState::kPortBusy: return "Port busy (another process)";
  }
  return "Unknown";
}

}  // namespace rp::dashboard::server
