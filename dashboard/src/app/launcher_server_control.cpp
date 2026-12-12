#include "launcher_server_control.hpp"

#include "app/server_launcher.hpp"

namespace rp::dashboard {

namespace {

server::RunState map_state(ServerLauncher::State state) {
  switch (state) {
    case ServerLauncher::State::kStopped: return server::RunState::kStopped;
    case ServerLauncher::State::kStarting: return server::RunState::kStarting;
    case ServerLauncher::State::kRunningOwned: return server::RunState::kRunningOwned;
    case ServerLauncher::State::kRunningAttached: return server::RunState::kRunningAttached;
    case ServerLauncher::State::kCrashed: return server::RunState::kCrashed;
    case ServerLauncher::State::kPortBusy: return server::RunState::kPortBusy;
  }
  return server::RunState::kStopped;
}

}  // namespace

server::StatusSnapshot LauncherServerControl::snapshot() const {
  server::StatusSnapshot snap;
  if (!launcher_) {
    snap.detail = "No server launcher in this build";
    return snap;
  }
  ServerLauncher::State state = launcher_->state();
  // Re-probe when the cached state could be stale: an attached external server
  // may have died, or someone may have started one by hand while we sat idle.
  // Loopback probes fail fast (ECONNREFUSED), so this stays cheap on the UI timer;
  // a hostname or an unanswering LAN address can cost up to the probe timeout.
  if (state == ServerLauncher::State::kRunningAttached ||
      state == ServerLauncher::State::kStopped) {
    const auto& opt = launcher_->options();
    const PortProbeResult probe = probe_control_port(opt.host, opt.port, 150);
    if (probe.state == PortProbeState::RoguePlayDashboard) {
      state = ServerLauncher::State::kRunningAttached;
    } else if (probe.state == PortProbeState::OccupiedByOther) {
      state = ServerLauncher::State::kPortBusy;
    } else if (state == ServerLauncher::State::kRunningAttached) {
      state = ServerLauncher::State::kStopped;  // external server went away
    }
  }
  snap.state = map_state(state);
  snap.owned = launcher_->started_by_us();
  snap.pid = snap.owned ? launcher_->child_pid() : launcher_->attached_pid();
  snap.uptime_seconds = static_cast<long long>(launcher_->uptime_seconds());
  const auto& opt = launcher_->options();
  snap.endpoint = url_host(opt.host) + ":" + std::to_string(opt.port);
  snap.detail = launcher_->last_status().toStdString();
  return snap;
}

bool LauncherServerControl::start(const ServerLaunchOptions& options, std::string* error) {
  if (!launcher_) {
    if (error) *error = "No server launcher in this build";
    return false;
  }
  const std::string invalid = validate_server_launch_options(options);
  if (!invalid.empty()) {
    if (error) *error = invalid;
    return false;
  }
  return launcher_->start_with_options(options);
}

bool LauncherServerControl::stop(std::string* error) {
  if (!launcher_) {
    if (error) *error = "No server launcher in this build";
    return false;
  }
  if (!launcher_->started_by_us()) {
    if (error) *error = "The control server was not started by this dashboard; stop it externally";
    return false;
  }
  return launcher_->stop_server();
}

bool LauncherServerControl::restart(std::string* error) {
  if (!launcher_) {
    if (error) *error = "No server launcher in this build";
    return false;
  }
  if (launcher_->state() == ServerLauncher::State::kRunningAttached) {
    if (error) *error = "Attached to an external server; restart it where it was started";
    return false;
  }
  launcher_->restart_server();
  return true;
}

std::vector<std::string> LauncherServerControl::log_tail(std::size_t max_lines) const {
  std::vector<std::string> out;
  if (!launcher_) return out;
  const QStringList lines = launcher_->log_tail(static_cast<int>(max_lines));
  out.reserve(static_cast<std::size_t>(lines.size()));
  for (const QString& line : lines) {
    out.push_back(line.toStdString());
  }
  return out;
}

}  // namespace rp::dashboard
