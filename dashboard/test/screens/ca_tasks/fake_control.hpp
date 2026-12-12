#pragma once

// A canned CA control for the S2 screen smoke tests: a QTcpServer on 127.0.0.1, port 0,
// that answers "METHOD /path?query" with a fixed status and JSON body and records every
// request. Unknown requests get 404 {"error": "not found"}. A reply can be held back for a
// while (delay) to make an older request land after a newer one. Header-only.

#include <QByteArray>
#include <QHostAddress>
#include <QMap>
#include <QObject>
#include <QPair>
#include <QString>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTimer>
#include <QVector>

#include "core/url_policy.hpp"
#include "net/api_client.hpp"

namespace rp::dashboard::test {

struct SeenRequest {
  QByteArray method;
  QByteArray target;  // path with query
  QByteArray body;
};

class FakeControl : public QObject {
 public:
  FakeControl() {
    server_.listen(QHostAddress(QStringLiteral("127.0.0.1")), 0);
    QObject::connect(&server_, &QTcpServer::newConnection, this, [this] {
      while (QTcpSocket* socket = server_.nextPendingConnection()) {
        auto* buffer = new QByteArray();
        QObject::connect(socket, &QTcpSocket::disconnected, socket, [socket, buffer] {
          delete buffer;
          socket->deleteLater();
        });
        QObject::connect(socket, &QTcpSocket::readyRead, socket, [this, socket, buffer] {
          buffer->append(socket->readAll());
          const int end = buffer->indexOf("\r\n\r\n");
          if (end < 0) return;
          const QByteArray head = buffer->left(end);
          int length = 0;
          for (const QByteArray& line : head.split('\n')) {
            const QByteArray l = line.trimmed();
            if (l.toLower().startsWith("content-length:")) length = l.mid(15).trimmed().toInt();
          }
          if (buffer->size() < end + 4 + length) return;
          const QList<QByteArray> first = head.left(head.indexOf('\r')).split(' ');
          SeenRequest seen{first.value(0), first.value(1), buffer->mid(end + 4, length)};
          buffer->clear();
          seen_.push_back(seen);
          const auto reply = replies_.value(seen.method + " " + seen.target,
                                            {404, QByteArray(R"({"error":"not found"})")});
          QByteArray out = "HTTP/1.1 " + QByteArray::number(reply.first) + " X\r\n" +
                           "Content-Type: application/json\r\nConnection: close\r\n" +
                           "Content-Length: " + QByteArray::number(reply.second.size()) +
                           "\r\n\r\n" + reply.second;
          const int hold = delays_.value(seen.method + " " + seen.target, 0);
          if (hold <= 0) {
            socket->write(out);
            socket->disconnectFromHost();
            return;
          }
          QTimer::singleShot(hold, socket, [socket, out] {
            socket->write(out);
            socket->disconnectFromHost();
          });
        });
      }
    });
  }

  quint16 port() const { return server_.serverPort(); }

  // `key` is "METHOD /path?query".
  void reply(const QByteArray& key, int status, const QByteArray& body) {
    replies_[key] = {status, body};
  }

  // Hold the reply to `key` back by `ms` milliseconds (0 sends it at once again).
  void delay(const QByteArray& key, int ms) { delays_[key] = ms; }

  const QVector<SeenRequest>& seen() const { return seen_; }
  int count(const QByteArray& method, const QByteArray& target) const {
    int n = 0;
    for (const auto& s : seen_) n += (s.method == method && s.target == target) ? 1 : 0;
    return n;
  }

  // A client for this server that sends no token.
  rp::dashboard::ApiClient* make_client(QObject* parent) const {
    const std::string url = "http://127.0.0.1:" + std::to_string(port());
    return new rp::dashboard::ApiClient(
        rp::dashboard::ApiTarget{rp::dashboard::validate_control_url(url).url, {}}, parent);
  }

 private:
  QTcpServer server_;
  QMap<QByteArray, QPair<int, QByteArray>> replies_;
  QMap<QByteArray, int> delays_;
  QVector<SeenRequest> seen_;
};

}  // namespace rp::dashboard::test
