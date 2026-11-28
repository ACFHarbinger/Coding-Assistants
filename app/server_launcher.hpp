#pragma once

#include <QObject>
#include <QProcess>
#include <QString>
#include <QTimer>

#include <filesystem>
#include <string>

#include "dashboard/core/server_config.hpp"

namespace rp::dashboard {

// Starts `python3 -m src.main serve` if the control loopback port is free,
// detects stale PID files, port conflicts with non-dashboard processes, and server
// crashes, and stops the child on exit ONLY if this process launched it.
class ServerLauncher : public QObject {
  Q_OBJECT

 public:
  explicit ServerLauncher(std::filesystem::path repo_root,
                          std::string host = "127.0.0.1",
                          int port = 8877,
                          std::filesystem::path data_root = {},
                          QObject* parent = nullptr);
  ~ServerLauncher() override;

  // Cleans stale PID files, checks port ownership, and spawns the control server if free.
  void ensure_running();

  // Stops any owned server and launches a fresh instance.
  void restart_server();

  // Terminates the child server cleanly ONLY if started_by_us() is true.
  void stop_if_owned();

  bool started_by_us() const { return ownership_.started_by_us(); }
  int child_pid() const { return owned_pid_; }
  int port() const { return port_; }
  std::filesystem::path pid_file_path() const { return pid_path_; }

 signals:
  void server_ready(bool started_by_us);
  void server_error(const QString& message);
  void server_crashed(const QString& message);
  void port_busy(const QString& message);
  void status_changed(const QString& message);

 private:
  void poll_ready();

  std::filesystem::path repo_root_;
  std::string host_;
  int port_ = 8877;
  std::filesystem::path data_root_;
  std::filesystem::path pid_path_;
  ServerOwnership ownership_;
  QProcess process_;
  QTimer ready_timer_;
  int ready_attempts_ = 0;
  int owned_pid_ = 0;
  QString last_output_;
};

}  // namespace rp::dashboard
