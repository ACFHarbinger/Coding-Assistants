// Standalone real-window Wayland verification & screenshot harness for the
// Lore Atlas 3D Building Model Viewer (#278 U6, #285 U8c).
//
// Usage:
//   ./atlas_building_demo [--screenshot-dir ~/RoguePlay-Data/screenshots/gemini-3] [--mode 285]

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

#include "dashboard/testutil/isolated_settings.hpp"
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
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  QString screenshot_dir;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--screenshot-dir" && i + 1 < argc) {
      screenshot_dir = QString::fromUtf8(argv[++i]);
    }
  }

  // Seed a throwaway temporary data root using exact U8a (#283) building IDs:
  //   iron_conservatory: academy_courtyard (.glb), academy_halls (pending), velvet_salon (.glb)
  //   sovereign_sanctum: sanctum_citadel (inferred, no .glb yet)
  const auto tmp_data = std::filesystem::temp_directory_path() / "rp_atlas_building_demo_285";
  std::error_code ec;
  std::filesystem::remove_all(tmp_data, ec);
  const auto reg_dir = tmp_data / "atlas" / "models" / "iron_conservatory";
  std::filesystem::create_directories(reg_dir, ec);

  std::string err;
  if (!rp::dashboard::atlas_buildings::write_architectural_test_glb(
          reg_dir / "academy_courtyard.glb", 0, &err) ||
      !rp::dashboard::atlas_buildings::write_architectural_test_glb(
          reg_dir / "velvet_salon.glb", 1, &err)) {
    std::cerr << "Failed to write test GLB: " << err << "\n";
    return 1;
  }

  // Also test opening a real U7 candidate blockout `.glb` (read-only copy into temp dir)
  // if present locally on Overseer Cross's machine.
  const auto real_candidate_dir =
      rp::dashboard::atlas_buildings::resolve_default_data_root() / "atlas" / "candidates" /
      "279" / "models" / "iron_conservatory";
  const auto real_candidate = real_candidate_dir / "academy_courtyard-1.glb";
  const bool has_real_candidate = std::filesystem::is_regular_file(real_candidate, ec);
  if (has_real_candidate) {
    const auto u7_dir = tmp_data / "atlas" / "models" / "quicksilver_gallery";
    std::filesystem::create_directories(u7_dir, ec);
    const auto gallery_cand =
        rp::dashboard::atlas_buildings::resolve_default_data_root() / "atlas" / "candidates" /
        "279" / "models" / "quicksilver_gallery" / "gallery_hall-1.glb";
    const auto src_glb =
        std::filesystem::is_regular_file(gallery_cand, ec) ? gallery_cand : real_candidate;
    std::filesystem::copy_file(src_glb, u7_dir / "gallery_hall.glb",
                               std::filesystem::copy_options::overwrite_existing, ec);
  }

  {
    std::ofstream mf(reg_dir / "buildings.json");
    mf << R"JSON({
      "buildings": [
        {
          "id": "academy_courtyard",
          "title": "Academy Courtyard",
          "file": "academy_courtyard.glb",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §5.3-5.4 (courtyard fire); Causeway island"
        },
        {
          "id": "academy_halls",
          "title": "Academy Halls",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §3.1 (nocturnal duelling academy halls)",
          "status": "Prompt approved — model pending"
        },
        {
          "id": "velvet_salon",
          "title": "Velvet Salon",
          "file": "velvet_salon.glb",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §3.1 (duelling academy & velvet salon)"
        }
      ]
    })JSON";
  }

  rp::dashboard::atlas_buildings::AtlasBuildingViewerWindow win;
  win.set_data_root(tmp_data);
  win.set_reduced_motion(true);
  // Open DIRECTLY on `velvet_salon` (the 3rd building in `iron_conservatory`) per #285!
  win.set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  win.open_building(QStringLiteral("iron_conservatory"), QStringLiteral("velvet_salon"),
                    QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                    QStringLiteral("drafted"));
  win.resize(1240, 760);
  win.show();

  if (screenshot_dir.isEmpty()) {
    const int rc = app.exec();
    std::filesystem::remove_all(tmp_data, ec);
    return rc;
  }

  QDir().mkpath(screenshot_dir);

  QTimer::singleShot(900, &win, [&]() {
    capture_window(win, screenshot_dir + QStringLiteral("/285_01_open_on_velvet_salon.png"));
    win.set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::Moonlit);
    win.open_building(QStringLiteral("iron_conservatory"), QStringLiteral("academy_courtyard"),
                      QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                      QStringLiteral("drafted"));
    QTimer::singleShot(600, &win, [&]() {
      capture_window(win, screenshot_dir + QStringLiteral("/285_02_open_on_academy_courtyard.png"));
      win.open_building(QStringLiteral("iron_conservatory"), QStringLiteral("academy_halls"),
                        QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                        QStringLiteral("drafted"));
      QTimer::singleShot(500, &win, [&]() {
        capture_window(win,
                       screenshot_dir + QStringLiteral("/285_03_pending_building_in_region.png"));
        win.open_building(QStringLiteral("sovereign_sanctum"), QStringLiteral("sanctum_citadel"),
                          QStringLiteral("The Sovereign Sanctum"), QStringLiteral("inferred"),
                          QStringLiteral("drafted"), QStringLiteral("Sanctum Citadel"),
                          QStringLiteral("inferred"), QStringLiteral("drafted"),
                          QStringLiteral("inferred from lore_bible.md §4 (draft spot)"));
        QTimer::singleShot(500, &win, [&]() {
          capture_window(win,
                         screenshot_dir + QStringLiteral("/285_04_inferred_sanctum_citadel.png"));
          if (has_real_candidate) {
            win.open_building(QStringLiteral("quicksilver_gallery"),
                              QStringLiteral("gallery_hall"),
                              QStringLiteral("The Quicksilver Gallery"),
                              QStringLiteral("overseer"), QStringLiteral("drafted"),
                              QStringLiteral("Gallery Hall"), QStringLiteral("overseer"),
                              QStringLiteral("drafted"),
                              QStringLiteral("lore_bible.md §3.2 & boss_2_brief.md"));
            QTimer::singleShot(650, &win, [&]() {
              capture_window(win,
                             screenshot_dir + QStringLiteral("/285_05_real_u7_blockout_glb.png"));
              std::filesystem::remove_all(tmp_data, ec);
              app.quit();
            });
          } else {
            std::filesystem::remove_all(tmp_data, ec);
            app.quit();
          }
        });
      });
    });
  });

  return app.exec();
}
