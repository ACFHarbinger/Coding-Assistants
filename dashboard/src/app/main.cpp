#include <QApplication>
#include <QCommandLineParser>
#include <QDir>
#include <QElapsedTimer>
#include <QFileInfo>
#include <QLoggingCategory>
#include <QPixmap>
#include <QString>
#include <QTimer>

#include <clocale>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <optional>

#include "app/main_window.hpp"
#include "app/server_launcher.hpp"
#include "app/single_instance.hpp"
#include "net/api_client.hpp"
#include "core/auth.hpp"
#include "core/ca_control.hpp"
#include "core/server_config.hpp"
#include "core/settings_store.hpp"
#include "core/url_policy.hpp"
#include "ui/frame/layout_store.hpp"
#include "screens/server/server_core.hpp"

namespace {

void install_qt_runtime_filters() {
  // NVIDIA cannot allocate GBM buffers for Chromium. Ask for Vulkan before Qt
  // WebEngine probes GBM and prints the fallback warning. Tests/users can still
  // set QTWEBENGINE_CHROMIUM_FLAGS themselves.
  if (!qEnvironmentVariableIsSet("QTWEBENGINE_CHROMIUM_FLAGS")) {
    qputenv("QTWEBENGINE_CHROMIUM_FLAGS",
            "--use-gl=angle --enable-features=Vulkan --use-vulkan=native");
  }
  // QT_LOGGING_RULES still overrides this. FFmpeg banner is a GPL notice; the
  // QFuture line is Qt Multimedia listing more than one audio device.
  QLoggingCategory::setFilterRules(
      "qt.qpa.services.warning=false\n"
      "qt.multimedia.ffmpeg.info=false\n"
      "qt.core.qfuture.continuations.warning=false\n");
  qInstallMessageHandler([](QtMsgType type, const QMessageLogContext& ctx, const QString& msg) {
    if (msg.contains(QLatin1String(
            "GBM is not supported with the current configuration. Fallback to Vulkan rendering in Chromium."))) {
      return;
    }
    if (msg.startsWith(QLatin1String("spaVisitChoice:"))) return;
    const QByteArray local = qFormatLogMessage(type, ctx, msg).toLocal8Bit();
    std::fwrite(local.constData(), 1, static_cast<size_t>(local.size()), stderr);
    std::fputc('\n', stderr);
  });
}

}  // namespace

int main(int argc, char* argv[]) {
  QElapsedTimer startup_timer;
  startup_timer.start();

  install_qt_runtime_filters();

  QApplication app(argc, argv);
  // libmpv and JSON formatting require C numeric locale after QApplication init.
  std::setlocale(LC_NUMERIC, "C");
  // CA names, so QSettings never shares Rogue Play's ("RoguePlay"/"rogue-play-dashboard").
  app.setApplicationName(rp::dashboard::ca::kApplicationName);
  app.setOrganizationName(rp::dashboard::ca::kOrganizationName);
  app.setDesktopFileName(rp::dashboard::ca::kApplicationName);
  app.setWindowIcon(rp::dashboard::MainWindow::make_app_icon());

  QCommandLineParser parser;
  parser.setApplicationDescription("Coding-Assistants Native Dashboard (Qt 6)");
  parser.addHelpOption();
  QCommandLineOption no_autostart("no-autostart", "Do not spawn the local CA control server.");
  QCommandLineOption screen_opt("screen", "Initial screen id or URI (e.g. ca-home).", "uri");
  QCommandLineOption new_instance("new-instance",
                                  "Start a separate window instead of focusing an existing one.");
  QCommandLineOption measure_startup("measure-startup",
                                     "Print milliseconds from main() to first paint on stdout.");
  QCommandLineOption reset_layout(
      "reset-layout",
      "Clear saved window geometry, last screen, splitter sizes, and per-screen filters/sorts.");
  QCommandLineOption smoke_exit("smoke-exit", "Show window briefly and exit 0 (offscreen smoke).");
  QCommandLineOption screenshot_opt(
      "screenshot", "Grab the window to a PNG after --screenshot-delay ms, then exit.", "png");
  QCommandLineOption screenshot_delay_opt("screenshot-delay",
                                          "Milliseconds before --screenshot grabs (default 1500).",
                                          "ms", "1500");
  parser.addOption(no_autostart);
  parser.addOption(screen_opt);
  parser.addOption(new_instance);
  parser.addOption(measure_startup);
  parser.addOption(reset_layout);
  parser.addOption(smoke_exit);
  parser.addOption(screenshot_opt);
  parser.addOption(screenshot_delay_opt);
  parser.process(app);

  const QString requested_screen = parser.value(screen_opt);
  const QString screenshot_path = parser.value(screenshot_opt);
  // A one-shot run (smoke or screenshot) never talks to another window or starts a server.
  const bool one_shot = parser.isSet(smoke_exit) || !screenshot_path.isEmpty();

  // CA data root (CA_HOME, else $ROGUE_PLAY_DATA/ca), as CA control resolves it. The
  // dashboard keeps its settings, layout and PID file under <root>/dashboard/, apart
  // from Rogue Play's.
  const std::filesystem::path data_root = rp::dashboard::ca::resolve_data_root();
  const std::filesystem::path exe_path =
      (argc > 0 && argv[0] != nullptr) ? std::filesystem::path(argv[0]) : std::filesystem::path{};
  const std::filesystem::path repo_root =
      rp::dashboard::resolve_repo_root(std::filesystem::current_path(), exe_path);

  // Single-instance handoff: unless a one-shot run or `--new-instance`, focus the
  // already-running CA dashboard for this data root and forward `--screen`.
  rp::dashboard::SingleInstanceGuard instance_guard(data_root);
  const bool use_single_instance = !one_shot && !parser.isSet(new_instance);
  if (use_single_instance) {
    rp::dashboard::SingleInstancePayload payload;
    payload.screen_uri = requested_screen;
    if (instance_guard.try_send_to_existing(payload)) {
      return 0;
    }
    instance_guard.start_listening();
  }

  rp::dashboard::SettingsStore settings(rp::dashboard::SettingsStore::default_path(data_root));
  settings.load();

  rp::dashboard::common::LayoutStore::set_backing_file(
      rp::dashboard::common::LayoutStore::backing_file_for_data_root(data_root.string()));
  if (parser.isSet(reset_layout)) {
    rp::dashboard::common::LayoutStore::clear_all();
    settings.set_string("ui.last_screen", rp::dashboard::ca::kHomeScreenId);
    settings.set_bool("window.has_pos", false);
    settings.set_bool("window.maximized", false);
    settings.set_int("window.width", 1360);
    settings.set_int("window.height", 860);
    settings.save();
  }

  rp::dashboard::ApiClient api(data_root);
<<<<<<< CA
  // The Server screen (lane 29) persists its launch form under server.*; aim the API
  // client at the saved loopback endpoint (default 8878) unless the operator pinned
  // one via CA_CONTROL_URL. Always set it: the client's own default is Rogue Play's
  // (ROGUE_PLAY_CONTROL_URL or 127.0.0.1:8877), which this dashboard must not poll.
  const rp::dashboard::server::ServerFormState server_form =
      rp::dashboard::server::load_server_form(&settings);
  const std::string form_url =
      "http://" + server_form.options.host + ":" + std::to_string(server_form.options.port);
  // CA_CONTROL_URL wins unless it is invalid or on Rogue Play's port 8877.
  std::string url_warning;
  const std::string control_url = rp::dashboard::ca::choose_control_url(
      qgetenv(rp::dashboard::ca::kControlUrlEnv).toStdString(), form_url, &url_warning);
  if (!url_warning.empty()) std::cerr << url_warning << "\n";
  api.set_base_url(control_url);
=======
  // The Server screen (lane 29) persists its launch form under server.*; aim
  // the API client at the saved endpoint (a wildcard bind is dialled on
  // loopback) unless the operator pinned one via ROGUE_PLAY_CONTROL_URL.
  const rp::dashboard::server::ServerFormState server_form =
      rp::dashboard::server::load_server_form(&settings);
  if (!qEnvironmentVariableIsSet("ROGUE_PLAY_CONTROL_URL")) {
    api.set_base_url(
        "http://" +
        rp::dashboard::url_host(rp::dashboard::connect_host_for_bind(server_form.options.host)) +
        ":" + std::to_string(server_form.options.port));
  }
>>>>>>> RP
  const auto& url = api.base_url();

  std::optional<rp::dashboard::NavigationRequest> initial_nav;
  if (!requested_screen.isEmpty()) {
    initial_nav = rp::dashboard::parse_navigation_uri(requested_screen.toStdString());
  }

  rp::dashboard::ServerLauncher launcher(repo_root, url.host, url.port, data_root);
  launcher.set_options(server_form.options);
  rp::dashboard::MainWindow window(&api, &settings, &launcher, data_root.string(), repo_root.string(),
                              initial_nav);

  if (use_single_instance) {
    QObject::connect(&instance_guard, &rp::dashboard::SingleInstanceGuard::activation_requested,
                     &window, &rp::dashboard::MainWindow::activate_from_external);
  }

  const bool print_startup =
      parser.isSet(measure_startup) ||
      (std::getenv("ROGUE_PLAY_MEASURE_STARTUP") != nullptr &&
       std::string(std::getenv("ROGUE_PLAY_MEASURE_STARTUP")) == "1");
  if (print_startup) {
    QObject::connect(&window, &rp::dashboard::MainWindow::first_painted, &app, [&startup_timer]() {
      std::cout << "startup_first_paint_ms=" << startup_timer.elapsed() << std::endl;
    });
  }

  window.show();
  // Lane 29: auto-start is opt-in via the Server screen's persisted setting
  // (default off); --no-autostart still forces it off for this run.
  const bool auto_start_server = server_form.auto_start && !parser.isSet(no_autostart) && !one_shot;
  if (auto_start_server) {
    // Defer server launch by one event-loop turn so the window paints immediately.
    QTimer::singleShot(0, &launcher, &rp::dashboard::ServerLauncher::ensure_running);
  } else if (!parser.isSet(smoke_exit)) {
    QTimer::singleShot(0, &window, &rp::dashboard::MainWindow::check_control_health);
  }

  if (parser.isSet(smoke_exit)) {
    QTimer::singleShot(100, &app, &QApplication::quit);
  }

  int screenshot_status = 0;
  if (!screenshot_path.isEmpty()) {
    bool delay_ok = false;
    const int delay_ms = parser.value(screenshot_delay_opt).toInt(&delay_ok);
    QTimer::singleShot(delay_ok && delay_ms >= 0 ? delay_ms : 1500, &app,
                       [&app, &window, &screenshot_path, &screenshot_status]() {
                         const QFileInfo info(screenshot_path);
                         QDir().mkpath(info.absolutePath());
                         const QPixmap shot = window.grab();
                         if (shot.save(info.absoluteFilePath(), "PNG")) {
                           std::cout << "screenshot=" << info.absoluteFilePath().toStdString()
                                     << " size=" << shot.width() << "x" << shot.height()
                                     << std::endl;
                         } else {
                           std::cerr << "could not write screenshot "
                                     << info.absoluteFilePath().toStdString() << std::endl;
                           screenshot_status = 1;
                         }
                         app.quit();
                       });
  }

  const int code = app.exec();
  launcher.stop_if_owned();
  return code != 0 ? code : screenshot_status;
}
