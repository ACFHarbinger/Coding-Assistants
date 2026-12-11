#pragma once

#include <QElapsedTimer>
#include <QObject>
#include <QProcess>
#include <QString>
#include <QStringList>
#include <QTimer>

#include <filesystem>
#include <string>

#include "core/server_config.hpp"

namespace rp::dashboard {

<<<<<<< CA
// Starts CA control (`python3 -m src.main serve` in <repo>/control) if the loopback
// port is free, attaches to an already-running CA control server instead of launching a
// second one (only when GET /health says "service": "ca-control"), detects stale PID
// files, port conflicts with anything else (Rogue Play's control server included),
=======
// Starts `python3 -m src.main serve` if the control port is free,
// attaches to an already-running dashboard control server instead of launching a
// second one, detects stale PID files, port conflicts with non-dashboard processes,
>>>>>>> RP
// and server crashes, and stops the child on exit ONLY if this process launched it.
//
// The Server screen drives it through set_options()/start_with_options()/
// stop_server() and reads state(), uptime_seconds(), child_pid()/attached_pid()
// and log_tail() for the status card and live log.
class ServerLauncher : public QObject {
  Q_OBJECT

 public:
  enum class State {
    kStopped,          // no known control server
    kStarting,         // child spawned, waiting for /health
    kRunningOwned,     // healthy child process owned by this dashboard
    kRunningAttached,  // healthy external server on the port; never stopped by us
    kCrashed,          // owned child died or errored unexpectedly
    kPortBusy,         // a non-dashboard process holds the port
  };
  Q_ENUM(State)

  explicit ServerLauncher(std::filesystem::path repo_root,
                          std::string host = "127.0.0.1",
                          int port = 8878,
                          std::filesystem::path data_root = {},
                          QObject* parent = nullptr);
  ~ServerLauncher() override;

  // Cleans stale PID files, checks port ownership, and spawns the control server if free.
  void ensure_running();

  // Stops any owned server and launches a fresh instance.
  void restart_server();

  // Terminates the child server cleanly ONLY if started_by_us() is true.
  void stop_if_owned();

  // Server screen API -------------------------------------------------------

  // Launch options used by ensure_running()/restart_server(). Invalid options
  // are rejected (returns false, emits server_error) and the old ones kept.
  bool set_options(const ServerLaunchOptions& options);
  const ServerLaunchOptions& options() const { return options_; }

  // Validates the options, then: no-op when an owned server already runs with
  // them; restarts the owned child when they changed; otherwise probes the
  // configured port and attaches to a healthy dashboard server or spawns one.
  // Never launches a second server next to a healthy one on the same port.
  bool start_with_options(const ServerLaunchOptions& options);

  // Stops the owned child. Refuses (false) when the server is external.
  bool stop_server();

  State state() const { return state_; }

  // Last status line shown on the status bar (also surfaced as snapshot detail
  // on the Server screen).
  QString last_status() const { return last_status_; }

  // Seconds since the owned child was spawned; -1 when stopped or attached
  // (an external server's uptime is unknowable from here).
  qint64 uptime_seconds() const;

  // PID recorded in the dashboard PID file for an attached external server
  // (0 when unknown, e.g. the server was started by hand in a terminal).
  int attached_pid() const { return attached_pid_; }

  // Last log lines (stdout+stderr, merged) of the owned child, oldest first.
  QStringList log_tail(int max_lines = 200) const;

  bool started_by_us() const { return ownership_.started_by_us(); }
  int child_pid() const { return owned_pid_; }
  int port() const { return options_.port; }
  std::filesystem::path pid_file_path() const { return pid_path_; }

 signals:
  void server_ready(bool started_by_us);
  void server_error(const QString& message);
  void server_crashed(const QString& message);
  void port_busy(const QString& message);
  void status_changed(const QString& message);
  void state_changed(rp::dashboard::ServerLauncher::State state);
  void log_appended();

 private:
  void poll_ready();
  void set_state(State state);
  void post_status(const QString& message);
  void append_log_chunk(const QString& chunk);

  std::filesystem::path repo_root_;
  ServerLaunchOptions options_;
  std::filesystem::path data_root_;
  std::filesystem::path pid_path_;
  ServerOwnership ownership_;
  QProcess process_;
  QTimer ready_timer_;
  QElapsedTimer uptime_;
  int ready_attempts_ = 0;
  int owned_pid_ = 0;
  int attached_pid_ = 0;
  State state_ = State::kStopped;
  QString last_status_;
  QString last_output_;
  QStringList log_lines_;
};

}  // namespace rp::dashboard
