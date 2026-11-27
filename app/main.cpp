#include <QApplication>
#include <QCommandLineParser>
#include <QElapsedTimer>
#include <QTimer>

#include <clocale>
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

int main(int argc, char* argv[]) {
  QElapsedTimer startup_timer;
  startup_timer.start();

  QApplication app(argc, argv);
  // libmpv and JSON formatting require C numeric locale after QApplication init.
  std::setlocale(LC_NUMERIC, "C");
  app.setApplicationName("rogue-play-desk");
  app.setOrganizationName("RoguePlay");
  app.setDesktopFileName("rogue-play-desk");
  app.setWindowIcon(rp::desk::MainWindow::make_app_icon());

  QCommandLineParser parser;
  parser.setApplicationDescription("Rogue Play Native Desk (Qt 6 + libmpv)");
  parser.addHelpOption();
  QCommandLineOption no_autostart("no-autostart", "Do not spawn the local Python control server.");
  QCommandLineOption screen_opt("screen", "Initial screen id or URI (e.g. extract).", "uri");
  QCommandLineOption video_opt("video", "Open a local video directly in the Extract screen.", "path");
  QCommandLineOption new_instance("new-instance",
                                  "Start a separate window instead of focusing an existing one.");
  QCommandLineOption measure_startup("measure-startup",
                                     "Print milliseconds from main() to first paint on stdout.");
  QCommandLineOption smoke_exit("smoke-exit", "Show window briefly and exit 0 (offscreen smoke).");
  parser.addOption(no_autostart);
  parser.addOption(screen_opt);
  parser.addOption(video_opt);
  parser.addOption(new_instance);
  parser.addOption(measure_startup);
  parser.addOption(smoke_exit);
  parser.addPositionalArgument("video", "Optional local video path to open in Extract.", "[video]");
  parser.process(app);

  QString requested_video = parser.value(video_opt);
  if (requested_video.isEmpty() && !parser.positionalArguments().isEmpty()) {
    requested_video = parser.positionalArguments().first();
  }
  const QString requested_screen = parser.value(screen_opt);

  const std::filesystem::path data_root = rp::desk::resolve_data_root();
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
      rp::desk::resolve_repo_root(std::filesystem::current_path(), exe_path);

  // Single-instance handoff: unless `--smoke-exit` or `--new-instance` is set,
  // focus the already-running desk for this ROGUE_PLAY_DATA and forward `--video` / `--screen`.
  rp::desk::SingleInstanceGuard instance_guard(data_root);
  const bool use_single_instance = !parser.isSet(smoke_exit) && !parser.isSet(new_instance);
  if (use_single_instance) {
    rp::desk::SingleInstancePayload payload;
    payload.video_path = requested_video;
    payload.screen_uri = requested_screen;
    if (instance_guard.try_send_to_existing(payload)) {
      return 0;
    }
    instance_guard.start_listening();
  }

  rp::desk::SettingsStore settings(rp::desk::SettingsStore::default_path(data_root));
  settings.load();

  rp::desk::ApiClient api(data_root);
  const auto& url = api.base_url();

  std::optional<rp::desk::NavigationRequest> initial_nav;
  if (!requested_video.isEmpty()) {
    initial_nav = rp::desk::NavigationRequest{
        "extract", {{"video", requested_video.toStdString()}}};
  } else if (!requested_screen.isEmpty()) {
    initial_nav = rp::desk::parse_navigation_uri(requested_screen.toStdString());
  }

  rp::desk::ServerLauncher launcher(repo_root, url.host, url.port, data_root);
  rp::desk::MainWindow window(&api, &settings, &launcher, data_root.string(), repo_root.string(),
                              initial_nav);

  if (use_single_instance) {
    QObject::connect(&instance_guard, &rp::desk::SingleInstanceGuard::activation_requested,
                     &window, &rp::desk::MainWindow::activate_from_external);
  }

  const bool print_startup =
      parser.isSet(measure_startup) ||
      (std::getenv("ROGUE_PLAY_MEASURE_STARTUP") != nullptr &&
       std::string(std::getenv("ROGUE_PLAY_MEASURE_STARTUP")) == "1");
  if (print_startup) {
    QObject::connect(&window, &rp::desk::MainWindow::first_painted, &app, [&startup_timer]() {
      std::cout << "startup_first_paint_ms=" << startup_timer.elapsed() << std::endl;
    });
  }

  window.show();
  if (!parser.isSet(no_autostart) && !parser.isSet(smoke_exit)) {
    // Defer server launch by one event-loop turn so the window paints immediately.
    QTimer::singleShot(0, &launcher, &rp::desk::ServerLauncher::ensure_running);
  } else if (!parser.isSet(smoke_exit)) {
    QTimer::singleShot(0, &window, &rp::desk::MainWindow::check_control_health);
  }

  if (parser.isSet(smoke_exit)) {
    QTimer::singleShot(100, &app, &QApplication::quit);
  }

  const int code = app.exec();
  launcher.stop_if_owned();
  return code;
}
