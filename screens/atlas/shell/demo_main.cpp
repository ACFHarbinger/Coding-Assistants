// Real-window verification & screenshot capture harness for Atlas Shell (#264, #275 U3).
// Saves screenshots strictly to --capture-dir (never inside the repo or worktree).
// Usage:
//   atlas_shell_demo --repo <repo_root> [--fixture <path>] --capture-dir ~/RoguePlay-Data/screenshots/gemini-2

#include <QApplication>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QPixmap>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>
#include <string>

#include "dashboard/core/url_policy.hpp"
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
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
  QString capture_dir;
  for (int i = 1; i + 1 < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--repo") repo_root = argv[++i];
    if (arg == "--fixture") fixture_override = argv[++i];
    if (arg == "--capture-dir") capture_dir = QString::fromLocal8Bit(argv[++i]);
  }

  // Isolate QSettings during demo capture so user layout isn't modified.
  const auto demo_ini = std::filesystem::temp_directory_path() / "rp_atlas_shell_demo_layout.ini";
  rp::dashboard::common::LayoutStore::set_backing_file(QString::fromStdString(demo_ini.string()));
  rp::dashboard::common::LayoutStore::clear_all();

  rp::dashboard::atlas_shell::AtlasScreen screen;
  rp::dashboard::ScreenContext ctx;
  ctx.repo_root = repo_root.string();
  screen.attach(ctx);

  auto* w = screen.atlas_widget();
  w->setWindowTitle("Rogue Play Dashboard — Lore Atlas UI Pass v1 (#275)");
  w->resize(1440, 880);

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
