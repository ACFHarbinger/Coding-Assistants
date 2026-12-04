#pragma once

// Adapter that exposes the app-level ServerLauncher to the Server screen
// through the Qt-free rp::dashboard::server::ServerControl interface
// (TASKS lane 29). Lives in app/ because ServerLauncher is shell code; the
// screen itself only sees the interface, which keeps server_qt free of any
// dependency on the shell and the screen testable with a fake control.

#include <memory>
#include <string>

#include "dashboard/screens/server/server_core.hpp"

namespace rp::dashboard {

class ServerLauncher;

class LauncherServerControl : public server::ServerControl {
 public:
  explicit LauncherServerControl(ServerLauncher* launcher) : launcher_(launcher) {}

  server::StatusSnapshot snapshot() const override;
  bool start(const ServerLaunchOptions& options, std::string* error) override;
  bool stop(std::string* error) override;
  bool restart(std::string* error) override;
  std::vector<std::string> log_tail(std::size_t max_lines) const override;

 private:
  ServerLauncher* launcher_ = nullptr;  // not owned; owned by main()
};

}  // namespace rp::dashboard
