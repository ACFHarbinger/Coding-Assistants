#include <QApplication>
#include <QCommandLineParser>
#include <QElapsedTimer>
#include <QLoggingCategory>
#include <QString>
#include <QTimer>

#include <clocale>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <optional>

#include "dashboard/app/main_window.hpp"
#include "dashboard/app/server_launcher.hpp"
#include "dashboard/app/single_instance.hpp"
#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/auth.hpp"
#include "dashboard/core/server_config.hpp"
#include "dashboard/core/settings_store.hpp"
#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/common/layout_store.hpp"
#include "dashboard/screens/server/server_core.hpp"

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
  app.setApplicationName("rogue-play-dashboard");
  app.setOrganizationName("RoguePlay");
  app.setDesktopFileName("rogue-play-dashboard");
  app.setWindowIcon(rp::dashboard::MainWindow::make_app_icon());

  QCommandLineParser parser;
  parser.setApplicationDescription("Rogue Play Native Dashboard (Qt 6 + libmpv)");
  parser.addHelpOption();
  QCommandLineOption no_autostart("no-autostart", "Do not spawn the local Python control server.");
  QCommandLineOption screen_opt("screen", "Initial screen id or URI (e.g. extract).", "uri");
  QCommandLineOption video_opt("video", "Open a local video directly in the Extract screen.", "path");
  QCommandLineOption new_instance("new-instance",
                                  "Start a separate window instead of focusing an existing one.");
  QCommandLineOption measure_startup("measure-startup",
                                     "Print milliseconds from main() to first paint on stdout.");
  QCommandLineOption reset_layout(
      "reset-layout",
      "Clear saved window geometry, last screen, splitter sizes, and per-screen filters/sorts.");
  QCommandLineOption smoke_exit("smoke-exit", "Show window briefly and exit 0 (offscreen smoke).");
  parser.addOption(no_autostart);
  parser.addOption(screen_opt);
  parser.addOption(video_opt);
  parser.addOption(new_instance);
  parser.addOption(measure_startup);
  parser.addOption(reset_layout);
  parser.addOption(smoke_exit);
  parser.addPositionalArgument("video", "Optional local video path to open in Extract.", "[video]");
  parser.process(app);

  QString requested_video = parser.value(video_opt);
  if (requested_video.isEmpty() && !parser.positionalArguments().isEmpty()) {
    requested_video = parser.positionalArguments().first();
  }
  const QString requested_screen = parser.value(screen_opt);

  const std::filesystem::path data_root = rp::dashboard::resolve_data_root();
  {
    // One-time move of <data>/desk/ (pre-rename) to <data>/dashboard/.
    std::error_code ec;
    const auto legacy = data_root / "desk";
    const auto current = data_root / "dashboard";
    if (std::filesystem::is_directory(legacy, ec) && !std::filesystem::exists(current, ec)) {
      std::filesystem::rename(legacy, current, ec);
    }
  }
  const std::filesystem::path exe_path =
      (argc > 0 && argv[0] != nullptr) ? std::filesystem::path(argv[0]) : std::filesystem::path{};
  const std::filesystem::path repo_root =
      rp::dashboard::resolve_repo_root(std::filesystem::current_path(), exe_path);

  // Single-instance handoff: unless `--smoke-exit` or `--new-instance` is set,
  // focus the already-running dashboard for this ROGUE_PLAY_DATA and forward `--video` / `--screen`.
  rp::dashboard::SingleInstanceGuard instance_guard(data_root);
  const bool use_single_instance = !parser.isSet(smoke_exit) && !parser.isSet(new_instance);
  if (use_single_instance) {
    rp::dashboard::SingleInstancePayload payload;
    payload.video_path = requested_video;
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
    settings.set_string("ui.last_screen", "overview");
    settings.set_bool("window.has_pos", false);
    settings.set_bool("window.maximized", false);
    settings.set_int("window.width", 1360);
    settings.set_int("window.height", 860);
    settings.save();
  }

  rp::dashboard::ApiClient api(data_root);
  // The Server screen (lane 29) persists its launch form under server.*; aim
  // the API client at the saved loopback endpoint unless the operator pinned
  // one via ROGUE_PLAY_CONTROL_URL.
  const rp::dashboard::server::ServerFormState server_form =
      rp::dashboard::server::load_server_form(&settings);
  if (!qEnvironmentVariableIsSet("ROGUE_PLAY_CONTROL_URL")) {
    api.set_base_url("http://" + server_form.options.host + ":" +
                     std::to_string(server_form.options.port));
  }
  const auto& url = api.base_url();

  std::optional<rp::dashboard::NavigationRequest> initial_nav;
  if (!requested_video.isEmpty()) {
    initial_nav = rp::dashboard::NavigationRequest{
        "extract", {{"video", requested_video.toStdString()}}};
  } else if (!requested_screen.isEmpty()) {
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
  const bool auto_start_server =
      server_form.auto_start && !parser.isSet(no_autostart) && !parser.isSet(smoke_exit);
  if (auto_start_server) {
    // Defer server launch by one event-loop turn so the window paints immediately.
    QTimer::singleShot(0, &launcher, &rp::dashboard::ServerLauncher::ensure_running);
  } else if (!parser.isSet(smoke_exit)) {
    QTimer::singleShot(0, &window, &rp::dashboard::MainWindow::check_control_health);
  }

  if (parser.isSet(smoke_exit)) {
    QTimer::singleShot(100, &app, &QApplication::quit);
  }

  const int code = app.exec();
  launcher.stop_if_owned();
  return code;
}
