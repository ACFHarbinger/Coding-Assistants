// Verify the optional RP connection with an ephemeral loopback server and a fake CA transport.
#include <QApplication>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QHostAddress>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QTcpServer>
#include <QTcpSocket>
#include <QThread>

#include <iostream>
#include <functional>

#include "screens/ca_ops/ca_ops_screen.hpp"
#include "screens/ca_overview/ca_test_support.hpp"
#include "support/isolated_settings.hpp"

using rp::dashboard::ca_overview_ops::CaOpsWidget;
using rp::dashboard::ca_overview_ops::test::FakeTransport;

namespace {
bool wait_until(const std::function<bool()>& ready) {
  QElapsedTimer timer;
  timer.start();
  while (!ready() && timer.elapsed() < 3000) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 25);
    QThread::msleep(1);
  }
  return ready();
}
}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings settings;
  QApplication app(argc, argv);
  FakeTransport ca;
  qputenv("CA_DASHBOARD_TOKEN", "test-ca-token");
  qunsetenv("CA_RP_CREDIT_URL");
  qunsetenv("ROGUE_PLAY_DASHBOARD_TOKEN");
  {
    CaOpsWidget unconfigured(nullptr, &ca);
    if (!unconfigured.findChild<QLabel*>("rpCreditSetup")) return 1;
  }

  QTcpServer server;
  if (!server.listen(QHostAddress::LocalHost, 0)) return 1;
  qputenv("CA_RP_CREDIT_URL", "http://127.0.0.1:" + QByteArray::number(server.serverPort()));
  {
    CaOpsWidget missing_rp_token(nullptr, &ca);
    if (!missing_rp_token.findChild<QLabel*>("rpCreditSetup")) {
      std::cerr << "A CA token must not unlock RP credit\n";
      return 1;
    }
  }

  qputenv("ROGUE_PLAY_DASHBOARD_TOKEN", "test-rp-token");
  QList<QByteArray> requests;
  QObject::connect(&server, &QTcpServer::newConnection, &server, [&] {
    auto* peer = server.nextPendingConnection();
    QObject::connect(peer, &QTcpSocket::readyRead, peer, [&, peer, incoming = QByteArray{}]() mutable {
      incoming += peer->readAll();
      const auto end = incoming.indexOf("\r\n\r\n");
      if (end < 0) return;
      qsizetype length = 0;
      for (const auto& line : incoming.left(end).split('\n')) {
        if (line.toLower().startsWith("content-length:")) length = line.mid(15).trimmed().toInt();
      }
      if (incoming.size() < end + 4 + length) return;
      requests.append(incoming);
      const QJsonObject balance{{"left_usd", 300}, {"spent_usd", 0}, {"calls", 0}};
      QJsonObject response = balance;
      if (incoming.startsWith("POST ")) {
        response = QJsonDocument::fromJson(incoming.mid(end + 4)).object();
        response["model"] = "mock-vision";
        response["balance"] = balance;
      }
      const auto body = QJsonDocument(response).toJson(QJsonDocument::Compact);
      peer->write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " +
                  QByteArray::number(body.size()) + "\r\nConnection: close\r\n\r\n" + body);
      peer->disconnectFromHost();
    });
  });
  CaOpsWidget configured(nullptr, &ca);
  if (configured.findChild<QLabel*>("rpCreditSetup")) return 1;
  configured.select_tab("rp-credit");
  configured.set_active(true);
  auto* image = configured.findChild<QLineEdit*>("creditImage");
  auto* brief = configured.findChild<QPlainTextEdit*>("creditBrief");
  auto* submit = configured.findChild<QPushButton*>("creditSubmit");
  auto* result = configured.findChild<QPlainTextEdit*>("creditResult");
  if (!image || !brief || !submit || !result) return 1;
  image->setText("/control/test.png");
  brief->setPlainText("Check the outlines");
  if (!wait_until([&] { return submit->isEnabled(); })) return 1;
  submit->click();
  if (!wait_until([&] { return result->toPlainText().contains("mock-vision"); })) return 1;

  if (!ca.sent.empty() || requests.size() != 2 || !requests[0].startsWith("GET /credit/balance ") ||
      !requests[1].startsWith("POST /credit/critique ")) {
    std::cerr << "Expected only an RP balance read and an RP critique plan\n";
    return 1;
  }
  for (const auto& request : requests) {
    if (!request.toLower().contains("\r\nauthorization: bearer test-rp-token\r\n") ||
        request.contains("test-ca-token")) {
      std::cerr << "Both requests must use RP credentials\n";
      return 1;
    }
  }
  const auto plan = QJsonDocument::fromJson(requests[1].mid(requests[1].indexOf("\r\n\r\n") + 4)).object();
  if (!plan["live"].isBool() || plan["live"].toBool() || plan["max_tokens"].toInt() != 800 ||
      plan["image"].toString() != image->text() || plan["brief"].toString() != brief->toPlainText()) {
    std::cerr << "An ordinary submission must plan the supplied image and brief\n";
    return 1;
  }
  return 0;
}
