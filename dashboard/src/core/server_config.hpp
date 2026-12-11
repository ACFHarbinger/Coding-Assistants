#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace rp::dashboard {

// User-tunable launch options for the loopback CA control server (Server screen).
// Mirrors `python3 -m src.main serve --host --port` run in <repo>/control.
struct ServerLaunchOptions {
  std::string host = "127.0.0.1";
  int port = 8878;  // CA control; 8877 is Rogue Play's and is refused
};

// Loopback-only guard: the dashboard may only ever launch/attach to a control
// server bound to this machine. Mirrors the control-URL policy in url_policy.
bool is_loopback_host(const std::string& host);

// Returns an empty string when the options are valid, else a human-readable error.
std::string validate_server_launch_options(const ServerLaunchOptions& options);

struct ServerLaunchSpec {
  std::string program;
  std::vector<std::string> arguments;
  std::filesystem::path working_directory;
  std::string pythonpath;
  std::string host;
  int port = 8878;
};

// Walks upward from `start_dir` looking for a directory containing
// `control/src/agents/routes/__init__.py` (CA control; Rogue Play has no such file).
std::filesystem::path find_repo_root(const std::filesystem::path& start_dir);

// Resolves repo root checking: (1) explicit env_override (or CA_REPO),
// (2) upward walk from start_dir, (3) upward walk from executable path.
std::filesystem::path resolve_repo_root(const std::filesystem::path& start_dir,
                                        const std::filesystem::path& exe_path = {},
                                        const std::string& env_override = {});

// Non-blocking loopback TCP reachability probe for `host:port`.
bool is_loopback_port_open(const std::string& host, int port, int timeout_ms = 200);

enum class PortProbeState {
  Free,
  RoguePlayDashboard,  // this dashboard's own control server: CA control here (name kept from RP)
  OccupiedByOther,
};

struct PortProbeResult {
  PortProbeState state = PortProbeState::Free;
  std::string detail;
};

// Probes `host:port` and, if open, checks `GET /health` to distinguish CA control
// (`"service": "ca-control"`) from any other process holding the port, Rogue Play's
// control server included.
PortProbeResult probe_control_port(const std::string& host, int port, int timeout_ms = 250);

// PID file tracking for autostarted control servers (`<data_root>/dashboard/control_server.pid`).
std::filesystem::path server_pid_file_path(const std::filesystem::path& data_root);

struct PidFileStatus {
  bool existed = false;
  int pid = 0;
  bool alive = false;
  bool removed_stale = false;
};

// Inspects an existing PID file; removes it cleanly if corrupt, dead, zombie, or
// recycled to an unrelated process.
PidFileStatus inspect_and_clean_stale_pid_file(const std::filesystem::path& pid_path);

bool write_server_pid_file(const std::filesystem::path& pid_path,
                           int pid,
                           const std::string& host,
                           int port);

void remove_server_pid_file_if_matches(const std::filesystem::path& pid_path, int pid);

// Read-only view of a PID file written by a previous dashboard run. Never
// removes or modifies the file (unlike inspect_and_clean_stale_pid_file).
struct ServerPidInfo {
  bool existed = false;
  int pid = 0;
  std::string host;
  int port = 0;
  bool alive = false;  // pid is alive and still looks like a Python/src.main process
};

ServerPidInfo peek_server_pid_file(const std::filesystem::path& pid_path);

// Builds the `python3 -m src.main serve --host H --port P` launch spec: run in
// <repo>/control with PYTHONPATH=. (CA control's command line).
ServerLaunchSpec build_server_launch_spec(const std::filesystem::path& repo_root,
                                          const std::string& host = "127.0.0.1",
                                          int port = 8878,
                                          const std::string& python_exe = "python3");

// Same, from the Server-screen options.
ServerLaunchSpec build_server_launch_spec(const std::filesystem::path& repo_root,
                                          const ServerLaunchOptions& options,
                                          const std::string& python_exe);

// Tracks whether the dashboard launched the control server process itself.
// Invariant: only stop the server on exit when `should_stop_on_exit()` is true.
class ServerOwnership {
 public:
  void mark_reused_existing() { started_by_us_ = false; }
  void mark_started_by_us() { started_by_us_ = true; }
  void mark_stopped() { started_by_us_ = false; }
  bool started_by_us() const { return started_by_us_; }
  bool should_stop_on_exit() const { return started_by_us_; }

 private:
  bool started_by_us_ = false;
};

}  // namespace rp::dashboard
