// Real-window verification & screenshot capture harness for Atlas Shell (#264, #275 U3).
// Saves screenshots strictly to --capture-dir (never inside the repo or worktree).
// Usage:
//   atlas_shell_demo --repo <repo_root> [--fixture <path>] --capture-dir ~/RoguePlay-Data/screenshots/gemini-2

#include <QApplication>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QPixmap>
#include <QScrollArea>
#include <QScrollBar>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>
#include <string>

#include "dashboard/core/api/api_client.hpp"
#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#include "dashboard/screens/atlas/shell/atlas_changes_panel.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"
#include "dashboard/screens/atlas/tiles/atlas_tiles_widget.hpp"
#include "dashboard/screens/common/layout_store.hpp"

namespace {

const char* kVelvetStylesheet = R"(
  QWidget { background: #140d0a; color: #f0e2d0; }
  QLineEdit, QListWidget, QTableWidget, QPlainTextEdit, QScrollArea {
    background: #221711; border: 1px solid #463022; padding: 4px; border-radius: 3px;
  }
  QHeaderView::section {
    background: #2b1d16; color: #f0e2d0; border: 1px solid #463022; padding: 4px 6px; font-weight: bold;
  }
  QGroupBox {
    border: 1px solid #463022; border-radius: 8px; margin-top: 10px; padding-top: 12px; font-weight: bold;
  }
  QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
  QPushButton { background: #d15648; color: #180f0a; border: none; padding: 5px 10px; border-radius: 5px; font-weight: bold; }
  QPushButton:hover { background: #e06a5c; }
  QPushButton:checked { background: #f6d37b; color: #180f0a; }
)";

}  // namespace

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  app.setStyleSheet(kVelvetStylesheet);

  std::filesystem::path repo_root = std::filesystem::current_path();
  std::filesystem::path fixture_override;
  QString api_url;
  QString capture_dir;
  for (int i = 1; i + 1 < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--repo") repo_root = argv[++i];
    if (arg == "--fixture") fixture_override = argv[++i];
    if (arg == "--api-url") api_url = QString::fromLocal8Bit(argv[++i]);
    if (arg == "--capture-dir") capture_dir = QString::fromLocal8Bit(argv[++i]);
  }

  // Isolate QSettings during demo capture so user layout isn't modified.
  const auto demo_ini = std::filesystem::temp_directory_path() / "rp_atlas_shell_demo_layout.ini";
  rp::dashboard::common::LayoutStore::set_backing_file(QString::fromStdString(demo_ini.string()));
  rp::dashboard::common::LayoutStore::clear_all();

  rp::dashboard::ApiClient live_api(std::filesystem::temp_directory_path());
  rp::dashboard::atlas_shell::AtlasScreen screen;
  rp::dashboard::ScreenContext ctx;
  ctx.repo_root = repo_root.string();
  if (!api_url.isEmpty()) {
    live_api.set_base_url(api_url.toStdString());
    ctx.api = &live_api;
  }
  screen.attach(ctx);

  auto* w = screen.atlas_widget();
  w->setWindowTitle("Rogue Play Dashboard — Lore Atlas (#296)");
  w->resize(1440, 880);

  if (!api_url.isEmpty()) {
    w->show();
    w->reload();
    if (capture_dir.isEmpty()) {
      return app.exec();
    }
    QDir().mkpath(capture_dir);
    auto grab = [&](const QString& filename) {
      app.processEvents();
      app.processEvents();
      const QPixmap pm = w->grab();
      const QString out = QDir(capture_dir).filePath(filename);
      pm.save(out, "PNG");
      std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x" << pm.height()
                << ")\n";
    };

    bool index_ready = false;
    bool changes_ready = false;
    bool started_capture = false;
    auto maybe_run = [&]() {
      if (!index_ready || !changes_ready || started_capture) return;
      started_capture = true;
      QTimer::singleShot(350, [&]() {
        std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";
        w->set_animations_enabled(false);
        w->fit_map();

        // 1. Live Character Inspector ("Charlotte") scrolled to Source Citation + live "Last changed".
        w->select_character(QStringLiteral("charlotte"), true);
        QTimer::singleShot(300, &app, [&app, &grab, w]() {
          if (auto* sa = w->findChild<QScrollArea*>()) {
            if (auto* sb = sa->verticalScrollBar()) sb->setValue(sb->maximum());
          }
          grab("296_01_charlotte_last_changed_live.png");

          // 2. Live Building Inspector ("Dead Capital" in Eastern Empire) with live "Last changed".
          w->select_building(QStringLiteral("eastern_empire"), QStringLiteral("dead_capital"), true);
          QTimer::singleShot(200, &app, [&app, &grab, w]() {
            if (auto* sa = w->findChild<QScrollArea*>()) {
              if (auto* sb = sa->verticalScrollBar()) sb->setValue(0);
            }
            grab("296_02_building_last_changed_live.png");

            // 3. Live "Changes" drawer tab (HEAD~20) showing the throwaway brief commit live at top.
            auto* cp = w->changes_panel();
            QObject::connect(
                cp, &rp::dashboard::atlas_shell::AtlasChangesPanel::feed_load_completed, &app,
                [&app, &grab, cp, step = 0](bool) mutable {
                  ++step;
                  if (step == 1) {
                    QTimer::singleShot(150, &app, [&grab, cp]() {
                      grab("296_03_recent_changes_tab_live.png");
                      // 4. Future ISO date -> Empty state strip.
                      cp->set_since_input(QStringLiteral("2099-01-01"), true);
                    });
                  } else if (step == 2) {
                    QTimer::singleShot(150, &app, [&grab, cp]() {
                      grab("296_04_changes_date_empty.png");
                      // 5. Invalid rev -> Error state strip with Retry.
                      cp->set_since_input(QStringLiteral("no_such_rev_296"), true);
                    });
                  } else if (step == 3) {
                    QTimer::singleShot(150, &app, [&app, &grab]() {
                      grab("296_05_changes_error_strip.png");
                      app.quit();
                    });
                  }
                });
            w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Changes);
          });
        });
      });
    };

    QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::index_load_completed, &app,
                     [&](bool ok) {
                       if (!ok) {
                         std::cerr << "atlas_shell_demo: live /lore/index fetch failed\n";
                         app.exit(1);
                         return;
                       }
                       index_ready = true;
                       maybe_run();
                     });
    QObject::connect(w, &rp::dashboard::atlas_shell::AtlasWidget::entity_changes_load_completed,
                     &app, [&](bool ok) {
                       if (!ok) {
                         std::cerr << "atlas_shell_demo: live /lore/changes fetch failed\n";
                         app.exit(1);
                         return;
                       }
                       changes_ready = true;
                       maybe_run();
                     });
    QTimer::singleShot(15000, &app, [&]() {
      std::cerr << "atlas_shell_demo: timed out waiting for live server capture\n";
      app.exit(2);
    });
    return app.exec();
  }

  const auto fixture = fixture_override.empty()
                           ? (repo_root / "control/test/fixtures/lore_index_v0.json")
                           : fixture_override;
  std::ifstream fin(fixture, std::ios::binary);
  const std::string index_json((std::istreambuf_iterator<char>(fin)),
                               std::istreambuf_iterator<char>());
  std::string load_err;
  if (index_json.empty() || !w->load_index_json(index_json, &load_err)) {
    std::cerr << "atlas_shell_demo: cannot load " << fixture << " " << load_err << "\n";
    return 1;
  }
  w->show();

  if (capture_dir.isEmpty()) {
    return app.exec();
  }

  QDir().mkpath(capture_dir);
  auto grab = [&](const QString& filename) {
    app.processEvents();
    app.processEvents();
    const QPixmap pm = w->grab();
    const QString out = QDir(capture_dir).filePath(filename);
    pm.save(out, "PNG");
    std::cout << "Captured: " << out.toStdString() << " (" << pm.width() << "x" << pm.height()
              << ")\n";
  };

  QTimer::singleShot(350, [&]() {
    std::cout << "QPA platform: " << QGuiApplication::platformName().toStdString() << "\n";

    // Disable crossfade delay during automated screenshot grabs so frames capture at full opacity.
    w->set_animations_enabled(false);

    // 1. Overview with reworked 46 px header, Iron Conservatory medallion & linked cast portraits.
    w->fit_map();
    w->select_pin("iron_conservatory", false);
    grab("275_01_overview_conservatory.png");

    // 2. Character side-panel portrait header: Charlotte (T0/mapped portrait, clean prose).
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=charlotte"));
    grab("275_02_character_charlotte_portrait.png");

    // 3. Safe Share: T0 ON -> masks non-T0/null-tier portrait cleanly with amber T0 MASK.
    w->set_safe_share(true);
    grab("275_03_safe_share_masked.png");
    w->set_safe_share(false);

    // 4. Missing portrait ('?') + clean prose: Thalassa.
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=thalassa"));
    grab("275_04_missing_portrait_thalassa.png");

    // 5. Open Gaps tab inside the right drawer.
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::OpenGaps);
    grab("275_05_open_gaps_tab.png");

    // 6. Collapsed drawer (100% edge-to-edge map focus) + Motion: ON badge visible.
    w->set_animations_enabled(true);
    w->set_drawer_tab(rp::dashboard::atlas_shell::DrawerTab::Inspector);
    w->set_drawer_collapsed(true);
    QTimer::singleShot(260, [&]() {
      grab("275_06_drawer_collapsed_full_map.png");

      // 7. Reopen drawer & verify Pin Nudge Workbench (N) + 2D Graph + Error strip.
      w->set_animations_enabled(false);
      w->set_drawer_collapsed(false);
      w->set_nudge_mode(true);
      w->select_pin("annex", true);
      emit w->map_widget()->pin_nudged(QStringLiteral("annex"), 0.634, 0.252);
      w->map_widget()->set_pin_uv_override(QStringLiteral("annex"), 0.634, 0.252);
      grab("275_07_nudge_workbench.png");
      w->nudge_workbench()->reset();
      w->set_nudge_mode(false);

      app.quit();
    });
  });

  return app.exec();
}
