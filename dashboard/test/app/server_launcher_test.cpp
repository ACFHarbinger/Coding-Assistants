// Integration test for ServerLauncher (lane 29): start / attach / stop /
// crash-restart / port-busy against a FAKE CA control server. The fake is a
// throwaway `control/src/main.py` in a temp repo root, so the launcher
// exercises its real launch path (`python3 -m src.main serve --host H --port P`
// in <repo>/control with PYTHONPATH=.) with zero test hooks in production code.
// Ports are picked free (bind port 0), never 8877 or 8878. Skips cleanly when
// python3 is unavailable.

#include <QApplication>
#include <QElapsedTimer>
#include <QProcess>
#include <QHostAddress>
#include <QStandardPaths>
#include <QTcpServer>
#include <QThread>

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <string>
#include <unistd.h>

#include "app/server_launcher.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  } else {
    std::cout << "OK: " << msg << "\n";
  }
}

bool wait_for(QApplication& app, const std::function<bool()>& pred, int timeout_ms) {
  QElapsedTimer timer;
  timer.start();
  while (timer.elapsed() < timeout_ms) {
    app.processEvents();
    if (pred()) return true;
    QThread::msleep(20);
  }
  app.processEvents();
  return pred();
}

// Free loopback port: bind port 0, read the port, close. Never 8877/8878.
int pick_free_port() {
  for (int attempt = 0; attempt < 20; ++attempt) {
    QTcpServer probe;
    if (!probe.listen(QHostAddress::LocalHost, 0)) continue;
    const int port = probe.serverPort();
    probe.close();
    if (port != 8877 && port != 8878) return port;
  }
  return 0;
}

// Fake control server: a `src/main.py` that understands
// `serve --host H --port P --cpu-job-cap C --session-kind K` and serves the control server's
// /health signature.
// FAKE_SERVER_MODE=ok|exit|die_after_ready|rp ("rp" answers like Rogue Play's
// control server). It prints its argv, cwd, PYTHONPATH and CA_HOME.
const char* kFakeMainPy = R"PY(
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

def main():
    args = sys.argv[1:]
    port = 0
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    mode = os.environ.get("FAKE_SERVER_MODE", "ok")
    print("fake control server starting on port %d mode %s" % (port, mode), flush=True)
    print("fake args=%s" % " ".join(args), flush=True)
    print("fake cwd=%s" % os.getcwd(), flush=True)
    print("fake pythonpath=%s" % os.environ.get("PYTHONPATH", ""), flush=True)
    print("fake ca_home=%s" % os.environ.get("CA_HOME", ""), flush=True)
    if mode == "exit":
        sys.exit(3)
    service = "rogue-play-dashboard" if mode == "rp" else "ca-control"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/health":
                body = json.dumps({"ok": True, "service": service}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", port), Handler)
    print("fake control server listening", flush=True)
    if mode == "die_after_ready":
        threading.Timer(1.0, server.shutdown).start()
        server.serve_forever()
        sys.exit(1)
    server.serve_forever()

main()
)PY";

const char* kPlainHttpServerPy = R"PY(
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

port = int(sys.argv[1])

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<html>not a control server</html>"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass

HTTPServer(("127.0.0.1", port), Handler).serve_forever()
)PY";

std::filesystem::path make_fake_repo(const std::filesystem::path& root) {
  const auto control_src = root / "control" / "src";
  std::filesystem::create_directories(control_src / "agents" / "routes");
  std::ofstream(control_src / "agents" / "routes" / "__init__.py") << "# CA repo marker\n";
  std::ofstream(control_src / "main.py") << kFakeMainPy;
  return root;
}

bool log_has(const rp::dashboard::ServerLauncher& launcher, const QString& line) {
  for (const auto& l : launcher.log_tail(50)) {
    if (l == line) return true;
  }
  return false;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  const QString python = QStandardPaths::findExecutable("python3");
  if (python.isEmpty()) {
    std::cout << "dashboard_server_launcher_test: python3 not found, skipping\n";
    return 77;  // ctest SKIP_RETURN_CODE
  }
  // An inherited PYTHONPATH must not reach the child: CA control runs with PYTHONPATH=.
  ::setenv("PYTHONPATH", "/nonexistent-inherited-pythonpath", 1);

  const auto base = std::filesystem::temp_directory_path() /
                    ("ca_server_launcher_test_" + std::to_string(::getpid()));
  const auto repo = make_fake_repo(base / "fake_repo");
  const auto data_root = base / "data";
  std::filesystem::create_directories(data_root);

  using rp::dashboard::ServerLauncher;
  const int kPortA = pick_free_port();
  const int kPortB = pick_free_port();
  const int kPortC = pick_free_port();
  const int kPortD = pick_free_port();
  check(kPortA > 0 && kPortB > 0 && kPortC > 0 && kPortD > 0, "free loopback ports picked");

  // --- 1. Start -> ready(owned) -> stop ------------------------------------
  {
    ServerLauncher launcher(repo, "127.0.0.1", kPortA, data_root);
    bool ready = false;
    bool ready_owned = false;
    QObject::connect(&launcher, &ServerLauncher::server_ready, &app,
                     [&](bool owned) { ready = true; ready_owned = owned; });
    qputenv("FAKE_SERVER_MODE", "ok");
    launcher.ensure_running();
    check(wait_for(app, [&] { return ready; }, 15000), "fake server becomes ready");
    check(ready_owned, "readiness reports started_by_us");
    check(launcher.state() == ServerLauncher::State::kRunningOwned, "state RunningOwned");
    check(launcher.started_by_us(), "ownership tracked");
    check(launcher.child_pid() > 0, "child pid recorded");
    check(launcher.uptime_seconds() >= 0, "uptime available for owned server");
    check(std::filesystem::exists(launcher.pid_file_path()), "pid file written");
    check(wait_for(app, [&] { return !launcher.log_tail(10).isEmpty(); }, 3000),
          "child stdout captured in log tail");
    bool saw_banner = false;
    for (const auto& line : launcher.log_tail(50)) {
      if (line.contains("fake control server")) saw_banner = true;
    }
    check(saw_banner, "log tail carries fake server output");
    check(log_has(launcher, QString("fake args=serve --host 127.0.0.1 --port %1 --cpu-job-cap 2 "
                                    "--session-kind loopback").arg(kPortA)),
          "launched as: python3 -m src.main serve --host H --port P --cpu-job-cap C --session-kind K");
    check(log_has(launcher, QStringLiteral("fake cwd=") +
                                QString::fromStdString(
                                    std::filesystem::canonical(repo / "control").string())),
          "launched in <repo>/control");
    check(log_has(launcher, QStringLiteral("fake pythonpath=.")), "launched with PYTHONPATH=. exactly (inherited value dropped)");
    check(log_has(launcher, QStringLiteral("fake ca_home=") +
                                QString::fromStdString(data_root.string())),
          "CA_HOME points the child at the dashboard's CA root");

    check(launcher.stop_server(), "stop_server succeeds on owned server");
    app.processEvents();
    check(launcher.state() == ServerLauncher::State::kStopped, "state Stopped after stop");
    check(!std::filesystem::exists(launcher.pid_file_path()), "pid file removed on stop");
    check(!rp::dashboard::is_loopback_port_open("127.0.0.1", kPortA, 200),
          "port free after stop (child really terminated)");
  }

  // --- 2. Attach to an externally started server; never stop it -------------
  {
    QProcess external;
    external.setProgram(python);
    external.setArguments(QStringList{QString::fromStdString((repo / "control" / "src" / "main.py").string()),
                                      QStringLiteral("serve"), QStringLiteral("--port"),
                                      QString::number(kPortB)});
    external.setProcessEnvironment([] {
      auto env = QProcessEnvironment::systemEnvironment();
      env.insert("FAKE_SERVER_MODE", "ok");
      return env;
    }());
    external.start();
    check(external.waitForStarted(3000), "external fake server spawned");
    check(wait_for(app, [&] { return rp::dashboard::is_loopback_port_open("127.0.0.1", kPortB, 200); },
                   10000),
          "external fake server answers");

    ServerLauncher launcher(repo, "127.0.0.1", kPortB, data_root);
    bool ready = false;
    bool ready_owned = true;
    QObject::connect(&launcher, &ServerLauncher::server_ready, &app,
                     [&](bool owned) { ready = true; ready_owned = owned; });
    launcher.ensure_running();
    check(wait_for(app, [&] { return ready; }, 5000), "attach path reports ready");
    check(!ready_owned, "attach reports started_by_us=false");
    check(launcher.state() == ServerLauncher::State::kRunningAttached, "state RunningAttached");
    check(launcher.child_pid() == 0, "no child pid when attached");
    check(launcher.uptime_seconds() == -1, "external uptime unknown");
    check(!launcher.stop_server(), "stop refused for external server");
    app.processEvents();
    check(rp::dashboard::is_loopback_port_open("127.0.0.1", kPortB, 200),
          "external server left running after refused stop");

    external.terminate();
    external.waitForFinished(3000);
  }

  // --- 3. Crash detection, then restart recovers ----------------------------
  {
    ServerLauncher launcher(repo, "127.0.0.1", kPortC, data_root);
    bool crashed = false;
    QObject::connect(&launcher, &ServerLauncher::server_crashed, &app,
                     [&](const QString&) { crashed = true; });
    qputenv("FAKE_SERVER_MODE", "exit");
    launcher.ensure_running();
    check(wait_for(app, [&] { return crashed; }, 10000), "immediate exit surfaces as crash");
    check(launcher.state() == ServerLauncher::State::kCrashed, "state Crashed");
    check(!launcher.started_by_us(), "ownership cleared after crash");

    bool ready = false;
    QObject::connect(&launcher, &ServerLauncher::server_ready, &app,
                     [&](bool) { ready = true; });
    qputenv("FAKE_SERVER_MODE", "ok");
    launcher.restart_server();
    check(wait_for(app, [&] { return ready; }, 15000), "restart after crash becomes ready");
    check(launcher.state() == ServerLauncher::State::kRunningOwned, "owned again after restart");
    launcher.stop_if_owned();
    app.processEvents();
  }

  // --- 4. Port busy: a non-dashboard process on the port ---------------------
  {
    const auto plain_py = base / "plain_http.py";
    std::ofstream(plain_py) << kPlainHttpServerPy;
    QProcess squatter;
    squatter.setProgram(python);
    squatter.setArguments(QStringList{QString::fromStdString(plain_py.string()),
                                      QString::number(kPortC)});
    squatter.start();
    check(squatter.waitForStarted(3000), "plain HTTP squatter spawned");
    check(wait_for(app, [&] { return rp::dashboard::is_loopback_port_open("127.0.0.1", kPortC, 200); },
                   10000),
          "squatter answers on the port");

    ServerLauncher launcher(repo, "127.0.0.1", kPortC, data_root);
    bool busy = false;
    QObject::connect(&launcher, &ServerLauncher::port_busy, &app,
                     [&](const QString&) { busy = true; });
    launcher.ensure_running();
    check(wait_for(app, [&] { return busy; }, 5000), "non-dashboard port holder reported busy");
    check(launcher.state() == ServerLauncher::State::kPortBusy, "state PortBusy");
    check(!launcher.started_by_us(), "nothing spawned on a busy port");

    squatter.terminate();
    squatter.waitForFinished(3000);
  }

  // --- 5. Rogue Play's control server on the port: report busy, never attach ---
  {
    QProcess rp_server;
    rp_server.setProgram(python);
    rp_server.setArguments(QStringList{QString::fromStdString((repo / "control" / "src" / "main.py").string()),
                                       QStringLiteral("serve"), QStringLiteral("--port"),
                                       QString::number(kPortD)});
    rp_server.setProcessEnvironment([] {
      auto env = QProcessEnvironment::systemEnvironment();
      env.insert("FAKE_SERVER_MODE", "rp");
      return env;
    }());
    rp_server.start();
    check(rp_server.waitForStarted(3000), "Rogue Play-like control server spawned");
    check(wait_for(app, [&] { return rp::dashboard::is_loopback_port_open("127.0.0.1", kPortD, 200); },
                   10000),
          "Rogue Play-like control server answers");

    ServerLauncher launcher(repo, "127.0.0.1", kPortD, data_root);
    bool busy = false;
    bool ready = false;
    QObject::connect(&launcher, &ServerLauncher::port_busy, &app,
                     [&](const QString&) { busy = true; });
    QObject::connect(&launcher, &ServerLauncher::server_ready, &app, [&](bool) { ready = true; });
    launcher.ensure_running();
    check(wait_for(app, [&] { return busy; }, 5000),
          "rogue-play-dashboard /health is reported as port busy");
    check(!ready && launcher.state() == ServerLauncher::State::kPortBusy,
          "never attaches to Rogue Play's control server");
    check(!launcher.started_by_us(), "nothing spawned next to Rogue Play's control server");

    rp_server.terminate();
    rp_server.waitForFinished(3000);
  }

  std::filesystem::remove_all(base);
  if (g_failures == 0) {
    std::cout << "dashboard_server_launcher_test: all tests passed\n";
    return 0;
  }
  std::cerr << "dashboard_server_launcher_test: " << g_failures << " failure(s)\n";
  return 1;
}
