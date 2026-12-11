#pragma once

// Qt-free core of the dashboard "Server" screen (TASKS lane 29): the persisted
// launch form (host/port/auto-start; CA control takes no other options), uptime
// formatting, status snapshot model, and the ServerControl interface the app
// shell implements over ServerLauncher. Kept Qt-free so the core tests and the
// core-only build exercise everything except the widgets.

#include <cstddef>
#include <string>
#include <vector>

#include "core/server_config.hpp"
#include "core/settings_store.hpp"

namespace rp::dashboard::server {

// Settings keys in <data_root>/dashboard/native_settings.json.
inline constexpr const char* kKeyHost = "server.host";
inline constexpr const char* kKeyPort = "server.port";
inline constexpr const char* kKeyAutoStart = "server.auto_start";

struct ServerFormState {
  ServerLaunchOptions options;
  bool auto_start = false;  // dashboard launches the server on open (default off)
};

// Loads the form; missing/invalid persisted values fall back to defaults.
ServerFormState load_server_form(const rp::dashboard::SettingsStore* settings);
void save_server_form(rp::dashboard::SettingsStore* settings, const ServerFormState& form);

<<<<<<< CA
// Empty string when valid, else the human-readable reason (loopback-only host,
// port range, Rogue Play's port 8877).
=======
// Empty string when valid, else the human-readable reason (host syntax, port
// range, cpu cap range, session kind). Any valid host passes; a non-loopback
// one only earns a warning (non_loopback_warning in core/server_config).
>>>>>>> RP
std::string validate_server_form(const ServerFormState& form);

// Text of the Server screen's host warning, empty when none is due. The form
// host wins; otherwise a ROGUE_PLAY_CONTROL_URL pinned to a non-loopback host
// (`pinned_api_host`, empty when not pinned) also warns, because the dashboard
// then sends its bearer token there over plain HTTP.
std::string host_warning_text(const std::string& form_host, const std::string& pinned_api_host);

// "-1 -> '—'"; otherwise "42s", "4m 05s", "3h 04m 05s", "2d 3h 04m".
std::string format_uptime(long long seconds);

enum class RunState {
  kStopped,
  kStarting,
  kRunningOwned,
  kRunningAttached,
  kCrashed,
  kPortBusy,
};

struct StatusSnapshot {
  RunState state = RunState::kStopped;
  int pid = 0;                    // owned child, or attached server from the PID file; 0 unknown
  long long uptime_seconds = -1;  // -1 when stopped or attached (external uptime unknowable)
  bool owned = false;             // this dashboard may stop/restart it
  std::string endpoint;           // "127.0.0.1:8878"
  std::string detail;             // last launcher status/error line
};

const char* run_state_label(RunState state);

// Control surface the shell implements over ServerLauncher. The screen polls
// snapshot()/log_tail() on a timer (no callbacks), which keeps this interface
// trivially fakeable in tests.
class ServerControl {
 public:
  virtual ~ServerControl() = default;
  virtual StatusSnapshot snapshot() const = 0;
  virtual bool start(const ServerLaunchOptions& options, std::string* error) = 0;
  virtual bool stop(std::string* error) = 0;
  virtual bool restart(std::string* error) = 0;
  virtual std::vector<std::string> log_tail(std::size_t max_lines) const = 0;
};

}  // namespace rp::dashboard::server
