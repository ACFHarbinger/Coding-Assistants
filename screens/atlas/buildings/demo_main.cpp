// Standalone real-window Wayland verification & screenshot harness for the
// Lore Atlas 3D Building Model Viewer (#278, lane U6).
//
// Usage:
//   ./atlas_building_demo [--screenshot-dir ~/RoguePlay-Data/screenshots/gemini-3]

#include <QApplication>
#include <QDir>
#include <QImage>
#include <QPainter>
#include <QPixmap>
#include <QQuickWidget>
#include <QString>
#include <QTimer>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_viewer.hpp"

namespace {

void capture_window(rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow& win,
                    const QString& out_path) {
  QPixmap pm = win.grab();
  if (auto* qw = win.quick_widget()) {
    const QImage fb = qw->grabFramebuffer();
    if (!fb.isNull()) {
      QPainter p(&pm);
      const QPoint pos = qw->mapTo(&win, QPoint(0, 0));
      p.drawImage(QRect(pos, qw->size()), fb);
    }
  }
  pm.save(out_path);
  std::cout << "saved " << out_path.toStdString() << " (" << pm.width() << "x" << pm.height()
            << ")\n";
}

}  // namespace

int main(int argc, char** argv) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  QString screenshot_dir;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--screenshot-dir" && i + 1 < argc) {
      screenshot_dir = QString::fromUtf8(argv[++i]);
    }
  }

  // Create a throwaway temporary data dir with two genuine architectural glTF 2.0 `.glb`
  // models + one pending entry for `iron_conservatory`, and zero models for `sovereign_sanctum`.
  const auto tmp_data = std::filesystem::temp_directory_path() / "rp_atlas_building_demo";
  std::error_code ec;
  std::filesystem::remove_all(tmp_data, ec);
  const auto reg_dir = tmp_data / "atlas" / "models" / "iron_conservatory";
  std::filesystem::create_directories(reg_dir, ec);

  std::string err;
  if (!rp::dashboard::atlas_buildings::write_architectural_test_glb(
          reg_dir / "conservatory_hall.glb", 0, &err) ||
      !rp::dashboard::atlas_buildings::write_architectural_test_glb(
          reg_dir / "velvet_salon.glb", 1, &err)) {
    std::cerr << "Failed to write test GLB: " << err << "\n";
    return 1;
  }
  {
    std::ofstream mf(reg_dir / "buildings.json");
    mf << R"({
      "buildings": [
        {"id": "main_duelling_hall", "title": "Main Duelling Hall", "file": "conservatory_hall.glb"},
        {"id": "velvet_salon_wing", "title": "Velvet Salon Wing", "file": "velvet_salon.glb"},
        {"id": "causeway_belltower", "title": "Causeway Belltower", "status": "Prompt approved — model pending"}
      ]
    })";
  }

  rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow win;
  win.set_data_root(tmp_data);
  win.set_reduced_motion(true);
  win.load_region(QStringLiteral("iron_conservatory"), QStringLiteral("The Iron Conservatory"),
                  QStringLiteral("overseer"), QStringLiteral("drafted"));
  win.resize(1240, 760);
  win.show();

  if (screenshot_dir.isEmpty()) {
    const int rc = app.exec();
    std::filesystem::remove_all(tmp_data, ec);
    return rc;
  }

  QDir().mkpath(screenshot_dir);

  QTimer::singleShot(900, &win, [&]() {
    capture_window(win, screenshot_dir + QStringLiteral("/278_01_moonlit_hall.png"));
    win.set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
    win.select_building(QStringLiteral("velvet_salon_wing"));
    QTimer::singleShot(550, &win, [&]() {
      capture_window(win, screenshot_dir + QStringLiteral("/278_02_warm_salon.png"));
      win.select_building(QStringLiteral("main_duelling_hall"));
      win.set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::Clay);
      QTimer::singleShot(550, &win, [&]() {
        capture_window(win, screenshot_dir + QStringLiteral("/278_03_clay_preset.png"));
        win.set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::Moonlit);
        win.set_wireframe_enabled(true);
        QTimer::singleShot(450, &win, [&]() {
          capture_window(win, screenshot_dir + QStringLiteral("/278_04_wireframe.png"));
          win.set_wireframe_enabled(false);
          win.load_region(QStringLiteral("sovereign_sanctum"),
                          QStringLiteral("The Sovereign Sanctum"), QStringLiteral("inferred"),
                          QStringLiteral("drafted"));
          QTimer::singleShot(450, &win, [&]() {
            capture_window(win, screenshot_dir + QStringLiteral("/278_05_empty_placeholder.png"));
            std::filesystem::remove_all(tmp_data, ec);
            app.quit();
          });
        });
      });
    });
  });

  return app.exec();
}
