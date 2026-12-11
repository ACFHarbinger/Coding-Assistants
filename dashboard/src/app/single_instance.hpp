#pragma once

#include <QLocalServer>
#include <QObject>
#include <QString>

#include <filesystem>

namespace rp::dashboard {

struct SingleInstancePayload {
  QString video_path;
  QString screen_uri;
};

// Single-instance coordinator over Qt QLocalServer / QLocalSocket, scoped per
// ROGUE_PLAY_DATA directory so normal launches reuse one dashboard window while
// isolated test runs stay independent.
class SingleInstanceGuard : public QObject {
  Q_OBJECT

 public:
  explicit SingleInstanceGuard(const std::filesystem::path& data_root,
                               QObject* parent = nullptr);
  ~SingleInstanceGuard() override;

  QString socket_name() const { return socket_name_; }
  bool is_listening() const { return server_.isListening(); }

  // If another instance is already listening on `socket_name_`, forwards the
  // activation payload, waits for acknowledgment, and returns true.
  // If no active instance answers (including stale socket files), returns false.
  bool try_send_to_existing(const SingleInstancePayload& payload, int timeout_ms = 500);

  // Begins listening for secondary launches (cleaning any stale socket first).
  bool start_listening();

  static QString socket_name_for_data_root(const std::filesystem::path& data_root);

 signals:
  void activation_requested(const QString& video_path, const QString& screen_uri);

 private:
  void handle_new_connection();

  QString socket_name_;
  QLocalServer server_;
};

}  // namespace rp::dashboard
