#include "screens/studio/studio_screen.hpp"

#include <QApplication>
#include <QElapsedTimer>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTimer>
#include <cassert>
#include <clocale>
#include <iostream>
#include "support/isolated_settings.hpp"

using namespace rp::dashboard::studio;

namespace {

struct Reply {
    int delay_ms = 0;
    bool ok = true;
};

// Loads the screen from a loopback server with the two replies timed as given, and
// returns the strip's state once both have been handled.
rp::dashboard::common::ScreenStatusStrip::State state_after_load(Reply workflows, Reply boards) {
    QTcpServer server;
    if (!server.listen(QHostAddress::LocalHost, 0)) qFatal("no spare loopback port");
    QObject::connect(&server, &QTcpServer::newConnection, &server, [&] {
        while (QTcpSocket* socket = server.nextPendingConnection()) {
            QObject::connect(socket, &QTcpSocket::readyRead, socket, [&, socket] {
                const bool is_boards = socket->readAll().contains("boards");
                const Reply reply = is_boards ? boards : workflows;
                QTimer::singleShot(reply.delay_ms, socket, [socket, reply, is_boards] {
                    const QByteArray body = is_boards ? R"({"boards":[]})" : R"({"workflows":[]})";
                    const QByteArray status = reply.ok ? "200 OK" : "500 Internal Server Error";
                    socket->write("HTTP/1.1 " + status + "\r\nContent-Length: " +
                                  QByteArray::number(body.size()) +
                                  "\r\nConnection: close\r\n\r\n" + body);
                    socket->disconnectFromHost();
                });
            });
        }
    });
    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:" +
                                            std::to_string(server.serverPort()))
            .url,
        {}});
    StudioWidget w;
    w.set_api_client(&api);
    w.refresh_all();
    QElapsedTimer clock;
    clock.start();
    // Both delays are far below this, so every reply has been handled by the end.
    while (clock.elapsed() < 1000) QCoreApplication::processEvents(QEventLoop::AllEvents, 20);
    return w.findChild<rp::dashboard::common::ScreenStatusStrip*>()->state();
}

bool expect_state(const char* what, Reply workflows, Reply boards,
                  rp::dashboard::common::ScreenStatusStrip::State wanted) {
    const auto got = state_after_load(workflows, boards);
    if (got == wanted) return true;
    std::cerr << "FAIL: " << what << " (strip state " << static_cast<int>(got) << ", wanted "
              << static_cast<int>(wanted) << ")\n";
    return false;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
    if (qEnvironmentVariableIsEmpty("QT_QPA_PLATFORM")) {
        qputenv("QT_QPA_PLATFORM", "offscreen");
    }
    QApplication app(argc, argv);
    std::setlocale(LC_NUMERIC, "C");

    rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
    StudioWidget w;
    w.set_api_client(&api);
    w.apply_workflows_json(R"({"workflows":["character_sheet","bg_pass"]})");
    assert(w.workflows().size() == 2);
    w.apply_boards_json(R"({
      "boards": [
        {"id":"b1","asset_id":"charlotte_01","workflow":"character_sheet","brief":"Portrait","prompt":"clean ink","seed":42,"status":"brief","variants":[{"id":"v1","source":"human","prompt":"clean ink","accepted":true}]}
      ]
    })");
    assert(w.boards().size() == 1);

    using State = rp::dashboard::common::ScreenStatusStrip::State;
    bool ok = expect_state("workflows then boards clears the loading bar", {0, true}, {200, true},
                           State::Hidden);
    ok &= expect_state("boards then workflows clears the loading bar", {200, true}, {0, true},
                       State::Hidden);
    ok &= expect_state("a late workflows failure clears the loading bar", {200, false}, {0, true},
                       State::Hidden);
    ok &= expect_state("a boards failure stays on the strip", {200, true}, {0, false},
                       State::Error);
    return ok ? 0 : 1;
}
