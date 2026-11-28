// Real-window verification & screenshot capture harness for Atlas Shell (#264).
// Saves screenshots strictly to --capture-dir (never inside the repo or worktree).
// Usage:
//   atlas_shell_demo --repo <repo_root> --capture-dir ~/RoguePlay-Data/screenshots/gemini-2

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
    border: 1px solid #463022; border-radius: 6px; margin-top: 10px; padding-top: 12px; font-weight: bold;
  }
  QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
  QPushButton { background: #d15648; color: #180f0a; border: none; padding: 5px 10px; border-radius: 4px; font-weight: bold; }
  QPushButton:hover { background: #e06a5c; }
  QPushButton:checked { background: #f6d37b; color: #180f0a; }
)";

}  // namespace

int main(int argc, char* argv[]) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");
  app.setStyleSheet(kVelvetStylesheet);

  std::filesystem::path repo_root = std::filesystem::current_path();
  QString capture_dir;
  for (int i = 1; i + 1 < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--repo") repo_root = argv[++i];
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
  w->setWindowTitle("Rogue Play Dashboard — Lore Atlas (#264)");
  w->resize(1380, 840);
  // The shared lane A fixture (same shape /lore/index serves), never a private copy.
  const auto fixture = repo_root / "control/test/fixtures/lore_index_v0.json";
  std::ifstream fin(fixture, std::ios::binary);
  const std::string index_json((std::istreambuf_iterator<char>(fin)), std::istreambuf_iterator<char>());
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

    // 1. Overview with base-map-locked.png + Causeway Island (3) cluster.
    w->fit_map();
    grab("264_01_atlas_map_overview.png");

    // 2. Causeway Island (3) click list + The Annex selected.
    w->open_causeway_cluster_list();
    w->select_pin("annex", true);
    grab("264_02_causeway_click_list.png");

    // 3. #/atlas?pin=sovereign_sanctum showing inferred confidence + untyped Michiko link ("?").
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?pin=sovereign_sanctum"));
    grab("264_03_sanctum_inferred_panel.png");

    // 4. #/atlas?who=thalassa with GDD/Mechanics toggled ON.
    screen.on_activated(rp::dashboard::parse_navigation_uri("#/atlas?who=thalassa"));
    w->set_show_mechanics(true);
    grab("264_04_character_who_thalassa.png");

    // 5. Relationship Graph view.
    w->set_show_mechanics(false);
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
    grab("264_05_relationship_graph.png");

    // 6. Pin nudge workbench (#263): preview only, never saved by the demo.
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
    w->set_nudge_mode(true);
    w->select_pin("annex", true);
    emit w->map_widget()->pin_nudged(QStringLiteral("annex"), 0.634, 0.252);
    w->map_widget()->set_pin_uv_override(QStringLiteral("annex"), 0.634, 0.252);
    emit w->map_widget()->pin_nudged(QStringLiteral("feline_homeland"), 0.2, 0.262);
    w->map_widget()->set_pin_uv_override(QStringLiteral("feline_homeland"), 0.2, 0.262);
    grab("264_07_nudge_workbench.png");
    w->nudge_workbench()->reset();
    w->set_nudge_mode(false);

    // 7. Server-down error banner with Retry on ScreenStatusStrip.
    w->set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Map);
    w->simulate_fetch_error(500, "lore index is not servable");
    grab("264_06_status_error_banner.png");

    app.quit();
  });

  return app.exec();
}
