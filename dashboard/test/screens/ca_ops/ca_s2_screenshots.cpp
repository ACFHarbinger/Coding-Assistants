// Screenshots of the lane S2 screens (ca-overview, ca-ops) against a running CA control.
// Not a ctest: run it by hand, offscreen, with a seeded control (seed_s2_screens.py):
//
//   QT_QPA_PLATFORM=offscreen ./ca_s2_screenshots --port <control port> --out <dir>
//
// Writes <dir>/ca-overview/<tab>-<theme>.png and <dir>/ca-ops/<tab>-<theme>.png for the
// themes velvet, obsidian and parchment. Ports 8877, 8878 and 5555 (live servers) are refused.
// Start that control with a temp CA_HOME and HOME and a PATH that holds no agent CLIs
// (claude, codex, gemini, agy, ...): the ca-ops Usage tab reads GET /ca/providers/quotas, and
// control runs any quota CLI it finds on PATH.

#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QPixmap>
#include <QVBoxLayout>
#include <QWidget>

#include <iostream>
#include <string>
#include <vector>

#include "core/ca_control.hpp"
#include "core/theme.hpp"
#include "core/url_policy.hpp"
#include "net/api_client.hpp"
#include "screens/ca_ops/ca_ops_screen.hpp"
#include "screens/ca_overview/ca_overview_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

void pump(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) {
    QApplication::processEvents(QEventLoop::AllEvents, 20);
  }
}

bool grab(QWidget* frame, const QString& path) {
  pump(150);
  const bool ok = frame->grab().save(path);
  std::cout << (ok ? "wrote " : "FAILED ") << path.toStdString() << "\n";
  return ok;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_overview_ops;

  int port = 0;
  QString out;
  int width = 1400, height = 900, wait_ms = 2500;
  const QStringList args = app.arguments();
  for (int i = 1; i + 1 < args.size(); ++i) {
    if (args[i] == "--port") port = args[++i].toInt();
    else if (args[i] == "--out") out = args[++i];
    else if (args[i] == "--wait-ms") wait_ms = args[++i].toInt();
  }
  if (port <= 0 || out.isEmpty()) {
    std::cerr << "usage: ca_s2_screenshots --port <control port> --out <dir> [--wait-ms N]\n";
    return 2;
  }
  if (port == 8878 || port == 5555) {
    std::cerr << "port " << port << " belongs to a live server on this machine; use a scratch control\n";
    return 2;
  }
  if (const std::string refusal = rp::dashboard::ca::control_port_refusal(port); !refusal.empty()) {
    std::cerr << refusal << "\n";
    return 2;
  }
  const auto url = rp::dashboard::validate_control_url("http://127.0.0.1:" + std::to_string(port));
  if (!url.ok) {
    std::cerr << "bad control URL: " << url.error << "\n";
    return 2;
  }
  rp::dashboard::ApiClient api(rp::dashboard::ApiTarget{url.url, {}});

  const std::vector<std::string> themes = {"velvet", "obsidian", "parchment"};
  int failures = 0;

  // ---- ca-overview --------------------------------------------------------------------------
  {
    QDir().mkpath(out + "/ca-overview");
    QWidget frame;
    auto* layout = new QVBoxLayout(&frame);
    layout->setContentsMargins(12, 12, 12, 12);
    CaOverviewScreen screen(&frame);
    layout->addWidget(screen.widget());
    rp::dashboard::ScreenContext ctx;
    ctx.api = &api;
    screen.attach(ctx);
    frame.resize(width, height);
    frame.show();
    screen.on_activated({"ca-overview", {}});
    pump(wait_ms);
    CaOverviewWidget* w = screen.overview_widget();
    // The timeline of the task with the most events: pick the first in the list.
    w->select_tab("timeline");
    if (w->timeline_task_box()->count() > 0) {
      w->show_timeline(w->timeline_task_box()->itemData(0).toString().toStdString());
    }
    w->select_tab("activity");
    pump(wait_ms);
    const std::vector<std::pair<std::string, int>> tabs = {{"overview", 0}, {"timeline", 1}, {"activity", 2}};
    for (const auto& theme : themes) {
      frame.setProperty("theme_id", QString::fromStdString(theme));
      frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
      w->refresh_overview();  // repaint tones for this theme
      w->refresh_activity();
      if (w->timeline_task_box()->count() > 0) {
        w->show_timeline(w->timeline_task_box()->itemData(0).toString().toStdString());
      }
      pump(wait_ms);
      for (const auto& [id, index] : tabs) {
        w->tabs()->setCurrentIndex(index);
        if (!grab(&frame, out + "/ca-overview/" + QString::fromStdString(id + "-" + theme) + ".png")) ++failures;
      }
    }
  }

  // ---- ca-ops -------------------------------------------------------------------------------
  {
    QDir().mkpath(out + "/ca-ops");
    QWidget frame;
    auto* layout = new QVBoxLayout(&frame);
    layout->setContentsMargins(12, 12, 12, 12);
    CaOpsScreen screen(&frame);
    layout->addWidget(screen.widget());
    rp::dashboard::ScreenContext ctx;
    ctx.api = &api;
    screen.attach(ctx);
    frame.resize(width, height);
    frame.show();
    screen.on_activated({"ca-ops", {}});
    pump(wait_ms);
    CaOpsWidget* w = screen.ops_widget();
    for (const auto& theme : themes) {
      frame.setProperty("theme_id", QString::fromStdString(theme));
      frame.setStyleSheet(QString::fromStdString(rp::dashboard::stylesheet_for_theme(theme)));
      for (const auto& [id, label] : ops_tabs()) {
        (void)label;
        w->select_tab(id);
        w->refresh();  // repaint tones for this theme
        pump(wait_ms);
        if (!grab(&frame, out + "/ca-ops/" + QString::fromStdString(id + "-" + theme) + ".png")) ++failures;
      }
    }
    screen.on_deactivated();
  }
  return failures == 0 ? 0 : 1;
}
