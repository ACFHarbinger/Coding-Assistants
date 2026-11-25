#pragma once

#include <QObject>
#include <QProcess>
#include <QString>
#include <QTimer>

#include <filesystem>
#include <string>

#include "desk/core/server_config.hpp"

namespace rp::desk {

// Starts `python3 -m src.main serve` if the control loopback port is free,
// and stops it on exit ONLY if this process launched it.
class ServerLauncher : public QObject {
  Q_OBJECT

 public:
  explicit ServerLauncher(std::filesystem::path repo_root,
                          std::string host = "127.0.0.1",
                          int port = 8877,
                          QObject* parent = nullptr);
  ~ServerLauncher() override;

  // Checks if port is already open; if free, spawns the Python control server.
  void ensure_running();

  // Terminates the child server cleanly ONLY if started_by_us() is true.
  void stop_if_owned();

  bool started_by_us() const { return ownership_.started_by_us(); }

 signals:
  void server_ready(bool started_by_us);
  void server_error(const QString& message);
  void status_changed(const QString& message);

 private:
  void poll_ready();

  std::filesystem::path repo_root_;
  std::string host_;
  int port_ = 8877;
  ServerOwnership ownership_;
  QProcess process_;
  QTimer ready_timer_;
  int ready_attempts_ = 0;
};

}  // namespace rp::desk
