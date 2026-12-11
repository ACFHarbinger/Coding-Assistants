// Offscreen GUI smoke test for the Server screen (lane 29). Drives the widget
// against a fake ServerControl — no real control server, no real launcher.

#include <QApplication>
#include <QCheckBox>
#include <QLineEdit>
#include <QPlainTextEdit>
#include <QPushButton>
#include <QSpinBox>

#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <unistd.h>

#include "screens/server/server_screen.hpp"
#include "core/settings_store.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

// Optional `--screenshots-dir <dir>` (outside the repo, AGENTS.md §4): grabs the
// widget in the stopped and owned-running states for the lane RELEASE.
std::string g_shots_dir;

void maybe_grab(QWidget* win, const std::string& filename) {
  if (g_shots_dir.empty() || !win) return;
  const QString out = QString::fromStdString(g_shots_dir + "/" + filename);
  win->grab().save(out);
  std::cout << "screenshot: " << out.toStdString() << "\n";
}

class FakeControl : public rp::dashboard::server::ServerControl {
 public:
  rp::dashboard::server::StatusSnapshot snap{};
  std::vector<std::string> log{"fake server line one", "fake server line two"};
  int start_calls = 0;
  int stop_calls = 0;
  int restart_calls = 0;
  rp::dashboard::ServerLaunchOptions last_options{};

  rp::dashboard::server::StatusSnapshot snapshot() const override { return snap; }

  bool start(const rp::dashboard::ServerLaunchOptions& options, std::string* error) override {
    (void)error;
    ++start_calls;
    last_options = options;
    snap.state = rp::dashboard::server::RunState::kRunningOwned;
    snap.owned = true;
    snap.pid = 4321;
    snap.uptime_seconds = 65;
    return true;
  }

  bool stop(std::string* error) override {
    (void)error;
    ++stop_calls;
    snap = rp::dashboard::server::StatusSnapshot{};
    return true;
  }

  bool restart(std::string* error) override {
    (void)error;
    ++restart_calls;
    snap.state = rp::dashboard::server::RunState::kRunningOwned;
    snap.owned = true;
    snap.pid = 4322;
    snap.uptime_seconds = 0;
    return true;
  }

  std::vector<std::string> log_tail(std::size_t max_lines) const override {
    (void)max_lines;
    return log;
  }
};

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::server;
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::string(argv[i]) == "--screenshots-dir") {
      g_shots_dir = argv[i + 1];
    }
  }

  const auto tmp = std::filesystem::temp_directory_path() /
                   ("rp_server_gui_smoke_" + std::to_string(::getpid()));
  std::filesystem::create_directories(tmp);
  rp::dashboard::SettingsStore settings(tmp / "native_settings.json");

  auto fake = std::make_shared<FakeControl>();
  ServerWidget widget;
  widget.set_control(fake);
  widget.set_context(nullptr, &settings);
  widget.resize(720, 640);
  widget.show();
  app.processEvents();

  // 1. Initial render: stopped, defaults in the form.
  check(widget.state_value()->text() == "Stopped", "initial state label is Stopped");
  check(widget.start_button()->isEnabled(), "Start enabled when stopped");
  check(!widget.stop_button()->isEnabled(), "Stop disabled when stopped");
  check(widget.restart_button()->isEnabled(), "Restart enabled when stopped");
  check(widget.host_edit()->text() == "127.0.0.1", "default host 127.0.0.1");
<<<<<<< CA
  check(widget.port_spin()->value() == 8878, "default port 8878");
=======
  check(widget.host_warning()->isHidden(), "no host warning on loopback");
  check(widget.port_spin()->value() == 8877, "default port 8877");
  check(widget.cap_spin()->value() == 2, "default cpu cap 2");
  check(widget.session_combo()->currentText() == "loopback", "default session kind loopback");
>>>>>>> RP
  check(!widget.autostart_check()->isChecked(), "auto-start off by default");
  check(widget.log_view()->toPlainText().contains("fake server line one") &&
            widget.log_view()->toPlainText().contains("fake server line two"),
        "log tail renders fake server lines");
  maybe_grab(&widget, "lane29_server_01_stopped.png");

  // 2. Validation: a malformed host never reaches the control surface.
  widget.host_edit()->setText("bad host");
  widget.start_button()->click();
  app.processEvents();
  check(fake->start_calls == 0, "malformed host: start not attempted");
  check(widget.state_value()->text() == "Stopped", "state unchanged after invalid start");

<<<<<<< CA
  // 2b. Rogue Play's port 8877 never reaches the control surface either.
  widget.host_edit()->setText("127.0.0.1");
  widget.port_spin()->setValue(8877);
  widget.start_button()->click();
  app.processEvents();
  check(fake->start_calls == 0, "port 8877: start not attempted");
=======
  // 2b. A non-loopback host is allowed but shows the warning (theme warn colour
  // via the serverHostWarning QSS rule); loopback hides it again.
  widget.host_edit()->setText("0.0.0.0");
  app.processEvents();
  check(!widget.host_warning()->isHidden(), "0.0.0.0 shows the host warning");
  check(widget.host_warning()->objectName() == "serverHostWarning", "warning has its QSS name");
  check(widget.host_warning()->text().contains("every network interface") &&
            widget.host_warning()->text().contains("plain HTTP"),
        "warning names the exposure and plain-HTTP tokens");
  check(widget.host_warning()->text().contains("allowed_hosts"),
        "warning points at allowed_hosts (Host check kept on every bind)");
  maybe_grab(&widget, "lane29_server_01b_open_host_warning.png");
  widget.start_button()->click();
  app.processEvents();
  widget.refresh_now();
  check(fake->start_calls == 1 && fake->last_options.host == "0.0.0.0",
        "0.0.0.0 start forwarded to the control surface");
  widget.stop_button()->click();
  app.processEvents();
  widget.refresh_now();
  fake->start_calls = 0;
  fake->stop_calls = 0;
  widget.host_edit()->setText("::1");
  app.processEvents();
  check(widget.host_warning()->isHidden(), "::1 hides the host warning");
  ServerFormState lan_form = widget.form_state();
  lan_form.options.host = "192.168.1.20";
  widget.set_form_state(lan_form);
  check(!widget.host_warning()->isHidden() &&
            widget.host_warning()->text().contains("192.168.1.20"),
        "loading a LAN host from settings shows the warning");
>>>>>>> RP

  // 3. Valid start: options forwarded, status card flips to owned-running.
  widget.host_edit()->setText("127.0.0.1");
  widget.port_spin()->setValue(8891);
  widget.start_button()->click();
  app.processEvents();
  widget.refresh_now();
  check(fake->start_calls == 1, "start called once");
  check(fake->last_options.host == "127.0.0.1" && fake->last_options.port == 8891,
        "form options forwarded to control");
  check(widget.state_value()->text().contains("started by this dashboard"),
        "state label shows owned running");
  check(widget.pid_value()->text() == "4321", "pid shown");
  check(widget.uptime_value()->text() == "1m 05s", "uptime formatted");
  check(widget.ownership_value()->text() == "This dashboard", "ownership label");
  check(!widget.start_button()->isEnabled(), "Start disabled while owned-running");
  check(widget.stop_button()->isEnabled(), "Stop enabled while owned-running");
  maybe_grab(&widget, "lane29_server_02_running_owned.png");

  // 4. Stop + restart round trip.
  widget.stop_button()->click();
  app.processEvents();
  widget.refresh_now();
  check(fake->stop_calls == 1, "stop called once");
  check(widget.state_value()->text() == "Stopped", "stopped after stop");
  widget.restart_button()->click();
  app.processEvents();
  widget.refresh_now();
  check(fake->restart_calls == 1, "restart called once");
  check(widget.pid_value()->text() == "4322", "restart updates pid");

  // 5. Attached (external) server: never stoppable/restartable from here.
  fake->snap = StatusSnapshot{};
  fake->snap.state = RunState::kRunningAttached;
  fake->snap.owned = false;
  fake->snap.pid = 777;
  fake->snap.uptime_seconds = -1;
  widget.refresh_now();
  check(widget.state_value()->text().contains("external"), "attached state label");
  check(widget.ownership_value()->text() == "External process", "attached ownership label");
  check(!widget.stop_button()->isEnabled(), "Stop disabled when attached");
  check(!widget.restart_button()->isEnabled(), "Restart disabled when attached");
  maybe_grab(&widget, "lane29_server_03_attached.png");

  // 6. Auto-start toggle persists immediately (default off -> on -> off).
  fake->snap = StatusSnapshot{};
  widget.refresh_now();
  widget.autostart_check()->setChecked(true);
  app.processEvents();
  rp::dashboard::SettingsStore reloaded(tmp / "native_settings.json");
  check(reloaded.load(), "settings file written after auto-start toggle");
  check(reloaded.get_bool("server.auto_start", false), "server.auto_start persisted true");
  check(reloaded.get_string("server.host", "") == "127.0.0.1" &&
            reloaded.get_int("server.port", 0) == 8891,
        "launch form persisted alongside auto-start");
  widget.autostart_check()->setChecked(false);
  app.processEvents();
  rp::dashboard::SettingsStore reloaded2(tmp / "native_settings.json");
  reloaded2.load();
  check(!reloaded2.get_bool("server.auto_start", true), "server.auto_start persisted false again");

  // 7. Screen wrapper: descriptor, attach, palette commands.
  ServerScreen screen(nullptr, fake);
  check(screen.descriptor().id == "server", "screen id is server");
  check(screen.descriptor().group == "Command & Telemetry", "screen group");
  rp::dashboard::ScreenContext ctx;
  ctx.settings = &settings;
  screen.attach(ctx);
  auto cmds = screen.commands();
  check(cmds.size() == 3, "three palette commands (start/stop/restart)");
  const int starts_before = fake->start_calls;
  fake->snap = StatusSnapshot{};  // stopped
  for (auto& cmd : cmds) {
    if (cmd.id == "server.start") cmd.invoke();
  }
  app.processEvents();
  check(fake->start_calls == starts_before + 1, "palette start command clicks through");

  std::filesystem::remove_all(tmp);
  if (g_failures == 0) {
    std::cout << "server_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "server_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
