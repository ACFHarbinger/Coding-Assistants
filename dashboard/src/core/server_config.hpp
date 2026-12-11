#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace rp::dashboard {

<<<<<<< CA
// User-tunable launch options for the loopback CA control server (Server screen).
// Mirrors `python3 -m src.main serve --host --port` run in <repo>/control.
=======
// User-tunable launch options for the control server (Server screen).
// Mirrors `python3 -m src.main serve --host --port --cpu-job-cap --session-kind`.
// The host defaults to loopback; any other address is allowed when the
// overseer chooses it, and the Server screen then shows a warning.
>>>>>>> RP
struct ServerLaunchOptions {
  std::string host = "127.0.0.1";
  int port = 8878;  // CA control; 8877 is Rogue Play's and is refused
};

// True for 127.0.0.1, localhost and ::1 (case-insensitive, IPv6 brackets ok).
bool is_loopback_host(const std::string& host);

// True for an IPv4 or IPv6 literal (0.0.0.0 and :: included) or an RFC 1123
// hostname. Rejects empty, whitespace, brackets and a leading '-' (the value
// goes into argv after --host).
bool is_valid_bind_host(const std::string& host);

// Address a client on this machine dials to reach a server bound to `host`:
// the wildcard 0.0.0.0 maps to 127.0.0.1 and :: to ::1; anything else is itself.
std::string connect_host_for_bind(const std::string& host);

// `host` as it goes in a URL authority: IPv6 literals get brackets.
std::string url_host(const std::string& host);

// Empty for a loopback host, else the warning the Server screen shows:
// the server is reachable from other machines, bearer tokens travel over
// plain HTTP, and only loopback names, the bound address and the
// allowed_hosts entries pass the server's Host check.
std::string non_loopback_warning(const std::string& host);

// The --session-kind the launcher passes: the form's kind, except that
// "loopback" on a non-loopback host becomes "network" (the server refuses a
// declared loopback kind there).
std::string server_session_kind_arg(const ServerLaunchOptions& options);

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

// Non-blocking TCP reachability probe for `host:port` (IPv4, IPv6 or a
// hostname; a wildcard bind host is probed on loopback).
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
