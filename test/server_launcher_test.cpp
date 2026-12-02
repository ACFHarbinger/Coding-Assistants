// Integration test for ServerLauncher (lane 29): start / attach / stop /
// crash-restart / port-busy against a FAKE control server. The fake is a
// throwaway `control/src/main.py` in a temp repo root, so the launcher
// exercises its real launch path (`python3 -m src.main serve --host ...`)
// with zero test hooks in production code. Skips cleanly when python3 is
// unavailable.

#include <QApplication>
#include <QElapsedTimer>
#include <QProcess>
#include <QStandardPaths>
#include <QThread>

#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <string>
#include <unistd.h>

#include "dashboard/app/server_launcher.hpp"
#include "dashboard/util/isolated_settings.hpp"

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

// Fake control server: a `src/main.py` that understands
// `serve --host H --port P --cpu-job-cap C --session-kind K` and serves the
// dashboard /health signature. FAKE_SERVER_MODE=ok|exit|die_after_ready.
const char* kFakeMainPy = R"PY(
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

def main():
    args = sys.argv[1:]
    port = 8877
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    mode = os.environ.get("FAKE_SERVER_MODE", "ok")
    print("fake control server starting on port %d mode %s" % (port, mode), flush=True)
    if mode == "exit":
        sys.exit(3)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/health":
                body = json.dumps({"ok": True, "service": "rogue-play-dashboard"}).encode()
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
  std::filesystem::create_directories(control_src);
  std::ofstream(control_src / "main.py") << kFakeMainPy;
  return root;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  const QString python = QStandardPaths::findExecutable("python3");
  if (python.isEmpty()) {
    std::cout << "dashboard_server_launcher_test: python3 not found, skipping\n";
    return 0;
  }

  const auto base = std::filesystem::temp_directory_path() /
                    ("rp_server_launcher_test_" + std::to_string(::getpid()));
  const auto repo = make_fake_repo(base / "fake_repo");
  const auto data_root = base / "data";
  std::filesystem::create_directories(data_root);

  using rp::dashboard::ServerLauncher;
  constexpr int kPortA = 19391;
  constexpr int kPortB = 19392;
  constexpr int kPortC = 19393;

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

  std::filesystem::remove_all(base);
  if (g_failures == 0) {
    std::cout << "dashboard_server_launcher_test: all tests passed\n";
    return 0;
  }
  std::cerr << "dashboard_server_launcher_test: " << g_failures << " failure(s)\n";
  return 1;
}
