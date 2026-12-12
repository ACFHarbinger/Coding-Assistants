#include "app/single_instance.hpp"

#include <QByteArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLocalSocket>

#include <cstdint>
#include <iomanip>
#include <sstream>

#include "core/ca_control.hpp"

namespace rp::dashboard {

namespace {

uint64_t fnv1a_64(const std::string& s) {
  uint64_t h = 14695981039346656037ULL;
  for (unsigned char c : s) {
    h ^= static_cast<uint64_t>(c);
    h *= 1099511628211ULL;
  }
  return h;
}

}  // namespace

QString SingleInstanceGuard::socket_name_for_data_root(const std::filesystem::path& data_root) {
  std::error_code ec;
  const auto canon = std::filesystem::weakly_canonical(data_root, ec);
  const std::string key = (ec || canon.empty()) ? data_root.string() : canon.string();
  std::ostringstream os;
  os << ca::kApplicationName << '-' << std::hex << std::setw(16) << std::setfill('0') << fnv1a_64(key);
  return QString::fromStdString(os.str());
}

SingleInstanceGuard::SingleInstanceGuard(const std::filesystem::path& data_root, QObject* parent)
    : QObject(parent), socket_name_(socket_name_for_data_root(data_root)) {
  QObject::connect(&server_, &QLocalServer::newConnection, this,
                   &SingleInstanceGuard::handle_new_connection);
}

SingleInstanceGuard::~SingleInstanceGuard() {
  if (server_.isListening()) {
    server_.close();
  }
}

bool SingleInstanceGuard::try_send_to_existing(const SingleInstancePayload& payload,
                                               int timeout_ms) {
  QLocalSocket sock;
  sock.connectToServer(socket_name_, QIODevice::ReadWrite);
  if (!sock.waitForConnected(timeout_ms)) {
    return false;
  }

  QJsonObject obj;
  if (!payload.video_path.isEmpty()) obj["video"] = payload.video_path;
  if (!payload.screen_uri.isEmpty()) obj["screen"] = payload.screen_uri;
  QByteArray line = QJsonDocument(obj).toJson(QJsonDocument::Compact);
  line.append('\n');

  sock.write(line);
  sock.flush();
  sock.waitForBytesWritten(timeout_ms);
  sock.waitForReadyRead(timeout_ms);
  const QByteArray ack = sock.readAll();
  sock.disconnectFromServer();
  return ack.contains("OK");
}

bool SingleInstanceGuard::start_listening() {
  if (server_.isListening()) return true;
  if (server_.listen(socket_name_)) return true;
  // Clean up stale socket file left after an unclean exit and retry once.
  QLocalServer::removeServer(socket_name_);
  return server_.listen(socket_name_);
}

void SingleInstanceGuard::handle_new_connection() {
  while (QLocalSocket* client = server_.nextPendingConnection()) {
    QObject::connect(client, &QLocalSocket::readyRead, this, [this, client]() {
      if (!client->canReadLine()) return;
      const QByteArray line = client->readLine().trimmed();
      client->write("OK\n");
      client->flush();
      client->disconnectFromServer();

      QString video_path;
      QString screen_uri;
      QJsonParseError err {};
      const QJsonDocument doc = QJsonDocument::fromJson(line, &err);
      if (err.error == QJsonParseError::NoError && doc.isObject()) {
        video_path = doc.object().value("video").toString();
        screen_uri = doc.object().value("screen").toString();
      }
      emit activation_requested(video_path, screen_uri);
    });
    QObject::connect(client, &QLocalSocket::disconnected, client, &QObject::deleteLater);
  }
}

}  // namespace rp::dashboard
