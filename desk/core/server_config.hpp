#pragma once

#include <filesystem>
#include <string>
#include <vector>

namespace rp::desk {

struct ServerLaunchSpec {
  std::string program;
  std::vector<std::string> arguments;
  std::filesystem::path working_directory;
  std::string pythonpath;
  std::string host;
  int port = 8877;
};

// Walks upward from `start_dir` looking for a directory containing `control/src/main.py`.
std::filesystem::path find_repo_root(const std::filesystem::path& start_dir);

// Non-blocking loopback TCP reachability probe for `host:port`.
bool is_loopback_port_open(const std::string& host, int port, int timeout_ms = 200);

// Builds the `python3 -m src.main serve` launch spec matching control/src/main.py.
ServerLaunchSpec build_server_launch_spec(const std::filesystem::path& repo_root,
                                          const std::string& host = "127.0.0.1",
                                          int port = 8877,
                                          const std::string& python_exe = "python3");

// Tracks whether the desk launched the control server process itself.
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

}  // namespace rp::desk
