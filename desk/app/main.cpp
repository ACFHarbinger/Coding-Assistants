#include <QApplication>
#include <QCommandLineParser>
#include <QTimer>

#include <clocale>
#include <filesystem>

#include "desk/app/main_window.hpp"
#include "desk/app/server_launcher.hpp"
#include "desk/core/api/api_client.hpp"
#include "desk/core/auth.hpp"
#include "desk/core/server_config.hpp"
#include "desk/core/settings_store.hpp"
#include "desk/core/url_policy.hpp"

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  // libmpv and JSON formatting require C numeric locale after QApplication init.
  std::setlocale(LC_NUMERIC, "C");
  app.setApplicationName("rogue-play-desk");
  app.setOrganizationName("RoguePlay");

  QCommandLineParser parser;
  parser.setApplicationDescription("Rogue Play Native Desk (Qt 6 + libmpv)");
  parser.addHelpOption();
  QCommandLineOption no_autostart("no-autostart", "Do not spawn the local Python control server.");
  QCommandLineOption screen_opt("screen", "Initial screen id or URI (e.g. extract).", "uri");
  QCommandLineOption video_opt("video", "Open a local video directly in the Extract screen.", "path");
  QCommandLineOption smoke_exit("smoke-exit", "Show window briefly and exit 0 (offscreen smoke).");
  parser.addOption(no_autostart);
  parser.addOption(screen_opt);
  parser.addOption(video_opt);
  parser.addOption(smoke_exit);
  parser.process(app);

  const std::filesystem::path data_root = rp::desk::resolve_data_root();
  const std::filesystem::path repo_root =
      rp::desk::find_repo_root(std::filesystem::current_path());

  rp::desk::SettingsStore settings(rp::desk::SettingsStore::default_path(data_root));
  settings.load();

  rp::desk::ApiClient api(data_root);
  const auto& url = api.base_url();

  rp::desk::ServerLauncher launcher(repo_root, url.host, url.port);
  rp::desk::MainWindow window(&api, &settings, &launcher, data_root.string(), repo_root.string());

  if (parser.isSet(video_opt)) {
    window.navigate_to(rp::desk::NavigationRequest{
        "extract", {{"video", parser.value(video_opt).toStdString()}}});
  } else if (parser.isSet(screen_opt)) {
    window.navigate_to(parser.value(screen_opt).toStdString());
  }

  window.show();
  if (!parser.isSet(no_autostart) && !parser.isSet(smoke_exit)) {
    launcher.ensure_running();
  } else {
    window.check_control_health();
  }

  if (parser.isSet(smoke_exit)) {
    QTimer::singleShot(100, &app, &QApplication::quit);
  }

  const int code = app.exec();
  launcher.stop_if_owned();
  return code;
}
