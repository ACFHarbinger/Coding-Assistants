// Offscreen smoke test of the Agents screen group in the union shell: the Agents nav group
// and ca-home, the Server screen, the control-health banner against fake /health servers (the
// control server and a foreign service), themes, single-instance handoff, the command palette,
// and window/route persistence. The Rogue Play screens' own smoke test is dashboard_gui_smoke.
// Every server here is in-process on a port picked free.

#include <QApplication>
#include <QHostAddress>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTreeWidget>
#include <unistd.h>

#include <clocale>
#include <filesystem>
#include <functional>
#include <iostream>
#include <string>
#include <thread>

#include "support/isolated_settings.hpp"
#include "app/main_window.hpp"
#include "app/server_launcher.hpp"
#include "app/single_instance.hpp"
#include "net/api_client.hpp"
#include "core/screen.h"
#include "core/settings_store.hpp"
#include "screens/agents/ca_home_screen.hpp"
#include "screens/server/server_screen.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool wait_for(QApplication& app, const std::function<bool()>& pred, int timeout_ms = 3000) {
  for (int waited = 0; waited < timeout_ms; waited += 10) {
    app.processEvents();
    if (pred()) return true;
    ::usleep(10000);
  }
  app.processEvents();
  return pred();
}

// A loopback port with nothing listening (bound once on port 0, then closed).
int closed_port() {
  QTcpServer probe;
  probe.listen(QHostAddress::LocalHost, 0);
  const int port = probe.serverPort();
  probe.close();
  return port;
}

// Answers every request with HTTP 200 and a fixed JSON body, inside the Qt event loop.
class FakeHealthServer : public QObject {
 public:
  explicit FakeHealthServer(QByteArray body) : body_(std::move(body)) {
    server_.listen(QHostAddress::LocalHost, 0);
    QObject::connect(&server_, &QTcpServer::newConnection, this, [this] {
      while (QTcpSocket* sock = server_.nextPendingConnection()) {
        QObject::connect(sock, &QTcpSocket::readyRead, sock, [this, sock] {
          sock->readAll();
          sock->write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " +
                      QByteArray::number(body_.size()) + "\r\nConnection: close\r\n\r\n" + body_);
          sock->disconnectFromHost();
        });
        QObject::connect(sock, &QTcpSocket::disconnected, sock, &QObject::deleteLater);
      }
    });
  }
  int port() const { return server_.serverPort(); }
  std::string url() const { return "http://127.0.0.1:" + std::to_string(port()); }

 private:
  QByteArray body_;
  QTcpServer server_;
};

QStringList nav_groups(const rp::dashboard::MainWindow& window) {
  QStringList out;
  for (int i = 0; i < window.nav_tree()->topLevelItemCount(); ++i) {
    out << window.nav_tree()->topLevelItem(i)->text(0);
  }
  return out;
}

}  // namespace

// The Agents screens main_window.cpp registers: ca-home, the CA screens (S1 3, S2 6, S3 2, S4 1,
// S5 1) and the Server screen, which both groups share. A lane that registers a screen bumps this.
constexpr int kAgentsShellScreens = 15;

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto tmp_root = std::filesystem::temp_directory_path() /
                        ("ca_dashboard_gui_smoke_" + std::to_string(::getpid()));
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  const int dead_port = closed_port();
  const std::string dead_url = "http://127.0.0.1:" + std::to_string(dead_port);
  rp::dashboard::SettingsStore settings(rp::dashboard::SettingsStore::default_path(tmp_root));
  rp::dashboard::ApiClient api(tmp_root);
  api.set_base_url(dead_url);
  rp::dashboard::ServerLauncher launcher(tmp_root, "127.0.0.1", dead_port, tmp_root);
  rp::dashboard::MainWindow window(&api, &settings, &launcher, tmp_root.string(), tmp_root.string());

  // 1. Navigation: the Agents group beside Rogue Play's groups; Overview is the home screen.
  check(window.active_screen_id() == "overview", "first launch opens the Overview home screen");
  const QStringList groups = nav_groups(window);
  check(groups.contains("Agents") && groups.contains("Command & Telemetry") &&
            groups.contains("Art Review"),
        "both screen groups are in the nav");
  check(window.nav_item_text("ca-home") == "Agents Home", "nav lists Agents Home");
  check(window.nav_item_text("server") == "Server", "nav lists Server");
  for (const char* id : {"ca-home", "ca-chat", "ca-memory", "ca-journal", "ca-topology",
                         "ca-overview", "ca-ops", "ca-tasks", "ca-board", "ca-schedule",
                         "ca-channels", "ca-terminals", "ca-settings", "ca-orchestrate", "server"}) {
    check(!window.nav_item_text(id).isEmpty(), id);
  }
  check(window.nav_item_text("overview") == "Overview" && window.nav_item_text("extract") == "Extract" &&
            window.nav_item_text("tasks") == "Tasks",
        "Rogue Play screens are listed beside the Agents screens");
  check(window.nav_item_text("ca-topology") == "Orion Topology", "nav lists Orion Topology");
  check(window.nav_item_text("ca-overview") == "Overview", "nav lists Overview");
  check(window.nav_item_text("ca-ops") == "Operations", "nav lists Operations");
  check(window.navigate_to("home") && window.active_screen_id() == "overview",
        "home alias opens Overview");
  check(window.navigate_to("agents") && window.active_screen_id() == "ca-home",
        "agents alias opens ca-home");
  window.set_nav_filter("uptime, live log");
  app.processEvents();
  check(window.visible_nav_item_count() == 1, "nav filter narrows to Server");
  window.set_nav_filter("");
  app.processEvents();

  // 2. ca-home: planned screens, and an unreachable control on a closed port.
  auto* home = dynamic_cast<rp::dashboard::agents::CaHomeScreen*>(window.screen_by_id("ca-home"));
  check(home != nullptr && home->home_widget() != nullptr, "ca-home is a CaHomeScreen");
  if (home && home->home_widget()) {
    auto* hw = home->home_widget();
    check(hw->planned_tree()->topLevelItemCount() == 13, "ca-home lists the 13 planned screens");
    hw->refresh();
    check(wait_for(app, [&] { return hw->health_label()->text().contains("not reachable"); }),
          "ca-home reports CA control unreachable on a closed port");
  }

  // 3. Server screen defaults: loopback, port 8878, auto-start off.
  check(window.navigate_to("server") && window.active_screen_id() == "server",
        "navigate to server");
  if (auto* srv = window.screen_by_id("server")) {
    auto* sw = qobject_cast<rp::dashboard::server::ServerWidget*>(srv->widget());
    check(sw != nullptr, "Server screen widget is a ServerWidget");
    if (sw) {
      check(sw->host_edit()->text() == "127.0.0.1", "Server form defaults to loopback");
      check(sw->port_spin()->value() == 8878, "Server form defaults to port 8878");
      check(!sw->autostart_check()->isChecked(), "Server auto-start defaults off");
    }
  }

  // 4. Health: closed port -> offline banner.
  window.check_control_health();
  check(wait_for(app, [&] { return window.is_offline_banner_visible(); }),
        "offline banner shown when control health fails");
  check(!window.is_control_online(), "control marked offline when port is closed");
  check(window.health_pill_text() == "Control: offline", "health pill reflects offline state");

  // 5. Health: CA control answers -> online, banner hidden, ca-home shows its fields.
  {
    FakeHealthServer ca(R"({"ok": true, "service": "ca-control", "version": "test"})");
    api.set_base_url(ca.url());
    window.check_control_health();
    check(wait_for(app, [&] { return window.is_control_online(); }), "ca-control /health is online");
    check(!window.is_offline_banner_visible(), "banner hidden once CA control answers");
    check(window.health_pill_text() == "Control: online (ca-control)", "health pill names ca-control");
    if (home && home->home_widget()) {
      auto* hw = home->home_widget();
      hw->refresh();
      check(wait_for(app, [&] { return hw->health_label()->text() == "CA control is online"; }),
            "ca-home shows CA control online");
      check(hw->health_table()->rowCount() == 3, "ca-home lists the /health fields");
    }
  }

  // 6. Health: Rogue Play's control server answers -> port busy, never online.
  {
    FakeHealthServer rp_server(R"({"ok": true, "service": "rogue-play-dashboard"})");
    api.set_base_url(rp_server.url());
    window.check_control_health();
    check(wait_for(app, [&] {
            return window.banner_mode() == rp::dashboard::MainWindow::BannerMode::PortBusy;
          }),
          "Rogue Play's /health is reported as port busy");
    check(!window.is_control_online(), "Rogue Play's control server is never treated as online");
    check(window.health_pill_text() == "Control: port busy", "health pill says port busy");
    check(window.offline_banner_text().contains("not CA control"), "banner says not CA control");
  }
  api.set_base_url(dead_url);

  // 7. Theme and screen cycling.
  window.apply_theme("obsidian");
  check(settings.get_string("ui.theme") == "obsidian", "theme persisted in SettingsStore");
  check(window.styleSheet().contains("#0d1017"), "obsidian QSS applied from shared palette");
  {
    const std::string before = window.active_screen_id();
    window.cycle_screen(1);
    check(window.active_screen_id() != before, "cycle_screen(1) leaves the current screen");
    window.cycle_screen(-1);
    check(window.active_screen_id() == before, "cycle_screen(-1) returns to the previous screen");
  }

  // 8. Single instance: a second launch forwards --screen to this window.
  {
    check(rp::dashboard::SingleInstanceGuard::socket_name_for_data_root(tmp_root)
              .startsWith("ca-dashboard-"),
          "single-instance socket uses the CA prefix");
    window.navigate_to("ca-home");
    rp::dashboard::SingleInstanceGuard primary(tmp_root);
    check(primary.start_listening(), "SingleInstanceGuard listens cleanly");
    QString got_screen;
    QObject::connect(&primary, &rp::dashboard::SingleInstanceGuard::activation_requested,
                     &window, [&](const QString& v, const QString& s) {
                       got_screen = s;
                       window.activate_from_external(v, s);
                     });
    bool sent = false;
    std::thread sender([&]() {
      rp::dashboard::SingleInstanceGuard secondary(tmp_root);
      rp::dashboard::SingleInstancePayload p;
      p.screen_uri = "server";
      sent = secondary.try_send_to_existing(p, 1500);
    });
    for (int i = 0; i < 80 && got_screen.isEmpty(); ++i) {
      app.processEvents();
      ::usleep(10000);
    }
    sender.join();
    check(sent, "secondary SingleInstanceGuard sent payload and received OK ack");
    check(window.active_screen_id() == "server", "forwarded --screen switches to server");
  }

  // 9. Command palette: jumps to both screens, screen actions, global actions, plugins.
  {
    window.navigate_to("ca-home");
    app.processEvents();
    int jump_count = 0;
    bool has_home_refresh = false;
    for (const auto& e : window.collect_palette_entries()) {
      if (e.kind == rp::dashboard::PaletteKind::ScreenJump) ++jump_count;
      if (e.id == "ca-home.refresh") has_home_refresh = true;
    }
    check(jump_count >= kAgentsShellScreens + 25 - 1,
          "Ctrl+K palette jumps to the Agents screens and Rogue Play's screens");
    check(has_home_refresh, "Ctrl+K palette surfaces ca-home's refresh action");

    auto* pal = window.open_command_palette();
    check(pal != nullptr && window.active_command_palette() == pal,
          "open_command_palette shows live dialog");
    pal->set_query("go to server");
    app.processEvents();
    check(pal->result_count() >= 1 && pal->selected_entry_id() == "screen.server",
          "palette query 'go to server' selects screen.server");
    check(pal->execute_selected(), "palette executes selected jump");
    app.processEvents();
    check(window.active_screen_id() == "server", "palette jump switches to Server");

    auto* pal2 = window.open_command_palette();
    pal2->set_query("theme parchment");
    app.processEvents();
    check(pal2->execute_selected(), "palette executes Switch Theme: Parchment");
    app.processEvents();
    check(window.current_theme() == "parchment", "palette theme action switches to parchment");
    window.apply_theme("velvet");

    struct PluginScreen final : public rp::dashboard::Screen {
      QWidget* w = new QWidget();
      int ran_count = 0;
      rp::dashboard::ScreenDescriptor descriptor() const override {
        return {"plugin-smoke", "Plugin Smoke", "Agents", "Custom screen command check"};
      }
      QWidget* widget() override { return w; }
      std::vector<rp::dashboard::ScreenCommand> commands() override {
        return {{"plugin.custom_ping", "Run Custom Plugin Ping", "Plugin Smoke", "Ctrl+P",
                 "custom ping plugin", [this]() { ++ran_count; }}};
      }
      std::vector<rp::dashboard::ShortcutHint> shortcuts() const override {
        return {{"Ctrl+P", "Trigger custom plugin ping", "Plugin"}};
      }
    };
    auto plugin = std::make_unique<PluginScreen>();
    PluginScreen* plugin_ptr = plugin.get();
    window.register_screen(std::move(plugin));
    check(window.navigate_to("plugin-smoke"), "navigate to a later lane's screen");
    auto* pal3 = window.open_command_palette();
    pal3->set_query("custom plugin ping");
    app.processEvents();
    check(pal3->selected_entry_id() == "plugin.custom_ping",
          "custom screen action discovered without editing MainWindow");
    check(pal3->execute_selected(), "custom screen action executes cleanly");
    app.processEvents();
    check(plugin_ptr->ran_count == 1, "custom screen action callback fired once");

    auto* help = window.open_shortcut_help();
    check(help != nullptr && help->rendered_keys().contains("Ctrl+P") &&
              help->rendered_keys().contains("Ctrl+K"),
          "F1 overlay lists the screen's and the global shortcuts");
    help->close();
    app.processEvents();
  }

  // 10. Window geometry and last screen persist across a restart.
  window.navigate_to("server");
  window.resize(1420, 820);
  window.show();
  app.processEvents();
  const int saved_w = window.width();
  const int saved_h = window.height();
  window.close();
  app.processEvents();

  rp::dashboard::SettingsStore reloaded(rp::dashboard::SettingsStore::default_path(tmp_root));
  check(reloaded.load(), "reloaded settings after MainWindow close");
  check(reloaded.get_string("ui.last_screen") == "server", "last screen persisted on close");
  check(reloaded.get_int("window.width", 0) == saved_w &&
            reloaded.get_int("window.height", 0) == saved_h && saved_w >= 1420 && saved_h >= 820,
        "window geometry persisted on close");
  {
    rp::dashboard::MainWindow window2(&api, &reloaded, &launcher, tmp_root.string(),
                                      tmp_root.string());
    check(window2.active_screen_id() == "server", "second MainWindow restores ui.last_screen");
    check(window2.width() == saved_w && window2.height() == saved_h,
          "second MainWindow restores saved window geometry");

    auto* pal = window2.open_command_palette();
    pal->set_query("reset layout");
    app.processEvents();
    check(pal->result_count() >= 1 && pal->selected_entry_id() == "global.reset_layout",
          "palette finds global.reset_layout");
    check(pal->execute_selected(), "palette executes Reset Layout");
    app.processEvents();
  }
  {
    rp::dashboard::SettingsStore after_reset(rp::dashboard::SettingsStore::default_path(tmp_root));
    after_reset.load();
    rp::dashboard::MainWindow window3(&api, &after_reset, &launcher, tmp_root.string(),
                                      tmp_root.string());
    check(window3.active_screen_id() == "overview", "launch after Reset Layout starts on Overview");

    window3.push_notification({rp::dashboard::NotificationSeverity::Success, "run-1",
                               "Run finished", "smoke", "ca-home"});
    check(window3.notification_visible() && window3.notification_text() == "Run finished",
          "toast notification shows");
    window3.dismiss_notification();
    check(!window3.notification_visible(), "toast notification dismisses");
  }

  std::filesystem::remove_all(tmp_root, ec);
  if (g_failures == 0) {
    std::cout << "dashboard_gui_smoke: all checks passed\n";
    return 0;
  }
  std::cerr << "dashboard_gui_smoke: " << g_failures << " failure(s)\n";
  return 1;
}
