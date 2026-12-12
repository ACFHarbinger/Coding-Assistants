#pragma once

// The Qt side of pty_session.hpp: one QSocketNotifier per master fd for output (and one for
// queued input while the PTY is full), and a 50 ms timer that reaps exits and escalates a
// kill, as pty.rs's wait thread did. Output and exits become signals in place of Tauri's
// `pty-output:<id>` and `pty-exit:<id>` events (plan §5, Events).

#include <QByteArray>
#include <QObject>
#include <QSocketNotifier>
#include <QString>
#include <QTimer>

#include <map>
#include <memory>
#include <string>

#include "pty_session.hpp"
#include "terminal_grid_model.hpp"

namespace rp::dashboard::ca_terminals {

class PtyHub : public QObject, public PtyBackend {
  Q_OBJECT

 public:
  explicit PtyHub(QObject* parent = nullptr);
  ~PtyHub() override;

  SpawnResult spawn(const std::string& session_id, const SpawnSpec& spec) override;
  void kill(const std::string& session_id) override;

  std::optional<std::string> write(const std::string& session_id, const std::string& data);
  std::optional<std::string> resize(const std::string& session_id, int rows, int cols);
  SessionStatus status(const std::string& session_id) const { return sessions_.status(session_id); }
  pid_t pid(const std::string& session_id) const { return sessions_.pid(session_id); }
  PtySessions& sessions() { return sessions_; }

 signals:
  void output(const QString& session_id, const QByteArray& bytes);
  void exited(const QString& session_id, const QString& detail);

 private:
  struct Watch {
    std::unique_ptr<QSocketNotifier> read;
    std::unique_ptr<QSocketNotifier> write;
  };
  void watch(const std::string& session_id);
  void drain(const std::string& session_id);
  void poll_all();

  PtySessions sessions_;
  std::map<std::string, Watch> watches_;
  QTimer poll_timer_;
};

}  // namespace rp::dashboard::ca_terminals
