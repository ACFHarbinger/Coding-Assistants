// Offscreen GUI smoke test for the Lore Atlas 3D Building Model Viewer (#278 U6, #285 U8c).
// Verifies:
//   1. Roadmap Rule 9: AtlasWidget opens cleanly WITHOUT constructing the 3D building viewer.
//   2. Opening directly on a given `building_id` (`open_building`) selects & frames that exact
//      building (not just the first building in the region), shows its name & confidence chips,
//      and keeps the full region building list intact.
//   3. Switching between buildings in the same region and opening on a pending/missing building id
//      displays the per-building missing-model placeholder while keeping sibling models clickable.
//   4. Regions with zero models still render the clean empty placeholder.
//   5. Orbit/zoom/reset, Moonlit/Warm Salon/Clay lighting presets, wireframe, and clean close work.
//   6. Camera view presets (Iso/Front/Back/Left/Right/Top) snap yaw/pitch, prev/next steps the
//      visible list, the sidebar filter narrows cards, the info panel collapses, and reload
//      re-scans the region GLBs.

#include <QApplication>
#include <QCoreApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QImage>
#include <QPainter>
#include <QPixmap>
#include <QQuickWidget>
#include <cstdlib>

#include <algorithm>
#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "dashboard/util/isolated_settings.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_viewer.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"

namespace {

int g_failures = 0;
int g_checks = 0;

void check(bool cond, const char* expr, int line) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL line " << line << ": " << expr << "\n";
    ++g_failures;
  }
}

#define EXPECT(expr) check((expr), #expr, __LINE__)

std::filesystem::path find_repo_root() {
  std::filesystem::path cur = std::filesystem::current_path();
  for (int i = 0; i < 8; ++i) {
    if (std::filesystem::exists(cur / "control/test/fixtures/lore_index_v0.json")) return cur;
    if (!cur.has_parent_path() || cur.parent_path() == cur) break;
    cur = cur.parent_path();
  }
  return {};
}

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

namespace ab = rp::dashboard::atlas_buildings;

void pump_for_ms(int ms) {
  QElapsedTimer t;
  t.start();
  while (t.elapsed() < ms) QCoreApplication::processEvents(QEventLoop::AllEvents, 10);
}

// Widgets + the Qt Quick 3D framebuffer composited on top (grab() alone leaves it blank).
void capture_viewer(ab::AtlasBuildingViewerWindow& win, const QString& out_path) {
  QPixmap pm = win.grab();
  if (auto* qw = win.quick_widget()) {
    const QImage fb = qw->grabFramebuffer();
    if (!fb.isNull()) {
      QPainter p(&pm);
      p.drawImage(QRect(qw->mapTo(&win, QPoint(0, 0)), qw->size()), fb);
    }
  }
  pm.save(out_path);
  std::cout << "capture: " << out_path.toStdString() << " (" << pm.width() << "x" << pm.height()
            << ")\n";
}

// RP_CAPTURE_SCREENSHOTS_DIR set: one viewer shot per model in the real data dir (read-only).
void capture_real_models(const QString& dir, const std::filesystem::path& repo_root) {
  const auto data = ab::resolve_default_data_root();
  const auto models = data / "atlas" / "models";
  std::error_code ec;
  if (!std::filesystem::is_directory(models, ec)) return;
  QDir().mkpath(dir);
  ab::AtlasBuildingViewerWindow win;
  win.set_data_root(data);
  win.set_repo_root(repo_root);
  win.set_reduced_motion(true);
  win.resize(1400, 820);
  win.show();
  pump_for_ms(200);
  std::vector<std::string> regions;
  for (const auto& de : std::filesystem::directory_iterator(models, ec)) {
    if (de.is_directory() && de.path().filename().string()[0] != '_') {
      regions.push_back(de.path().filename().string());
    }
  }
  std::sort(regions.begin(), regions.end());
  for (const auto& region : regions) {
    win.load_region(QString::fromStdString(region));
    const auto ids = win.catalog().buildings;
    for (const auto& b : ids) {
      if (!b.has_model) continue;
      win.select_building(QString::fromStdString(b.id));
      for (int i = 0; i < 100 && !win.model_loaded() && win.model_error().isEmpty(); ++i) pump_for_ms(30);
      pump_for_ms(250);
      capture_viewer(win, dir + QLatin1Char('/') + QString::fromStdString(region + "_" + b.id) +
                              QStringLiteral("_viewer.png"));
      std::cout << "capture:   loaded=" << win.model_loaded()
                << " err=" << win.model_error().toStdString()
                << " tris=" << win.info_triangles_text().toStdString()
                << " lods=" << win.info_lods_text().replace('\n', " | ").toStdString() << "\n";
    }
  }
  win.close();
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto repo_root = find_repo_root();
  EXPECT(!repo_root.empty());
  const std::string json = read_file(repo_root / "control/test/fixtures/lore_index_v0.json");
  EXPECT(!json.empty());

  // Seed a throwaway temp data root with 2 `.glb` models + 1 pending manifest entry under
  // `iron_conservatory`, and leave `sovereign_sanctum` empty.
  const auto tmp_data =
      std::filesystem::temp_directory_path() / "rp_atlas_building_gui_smoke";
  std::error_code ec;
  std::filesystem::remove_all(tmp_data, ec);
  const auto reg_dir = tmp_data / "atlas" / "models" / "iron_conservatory";
  std::filesystem::create_directories(reg_dir, ec);
  std::string glb_err;
  EXPECT(rp::dashboard::atlas_buildings::write_architectural_test_glb(
      reg_dir / "academy_courtyard.glb", 0, &glb_err));
  EXPECT(rp::dashboard::atlas_buildings::write_architectural_test_glb(
      reg_dir / "velvet_salon.glb", 1, &glb_err));
  EXPECT(ab::write_architectural_test_glb(reg_dir / "academy_courtyard_lod1.glb", 0, &glb_err, 1));
  EXPECT(ab::write_architectural_test_glb(reg_dir / "academy_courtyard_lod2.glb", 0, &glb_err, 2));
  {
    std::ofstream st(reg_dir / "academy_courtyard.stats.json");
    st << R"({"triangles": 1234, "seed": 27011, "footprint_metres": [20.0, 18.0], "under_budget": true})";
  }
  // Staged replacement for velvet_salon under a dev override root.
  const auto staged_root = tmp_data / "staged";
  EXPECT(ab::write_architectural_test_glb(staged_root / "iron_conservatory" / "velvet_salon.glb", 4,
                                          &glb_err));
  {
    std::ofstream mf(reg_dir / "buildings.json");
    mf << R"({
      "buildings": [
        {
          "id": "academy_courtyard",
          "title": "Academy Courtyard",
          "file": "academy_courtyard.glb",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §5.3-5.4"
        },
        {
          "id": "academy_halls",
          "title": "Academy Halls",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "status": "Prompt approved — model pending"
        },
        {
          "id": "velvet_salon",
          "title": "Velvet Salon",
          "file": "velvet_salon.glb",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §3.1"
        }
      ]
    })";
  }

  rp::dashboard::atlas_shell::AtlasWidget atlas;
  atlas.set_repo_root(repo_root);
  atlas.set_data_root(tmp_data);
  std::string err;
  EXPECT(atlas.load_index_json(json, &err));
  atlas.resize(1200, 760);
  atlas.show();
  QCoreApplication::processEvents();

  // Rule 9: Atlas MUST open without instantiating the 3D building viewer.
  EXPECT(!atlas.is_building_viewer_open());
  EXPECT(atlas.building_viewer_window() == nullptr);

  // Open via region first, then exercise U8c `open_building(region_id, building_id)`.
  EXPECT(atlas.select_pin(QStringLiteral("iron_conservatory"), false));
  atlas.open_building_viewer(QStringLiteral("iron_conservatory"));
  QCoreApplication::processEvents();

  auto* viewer = atlas.building_viewer_window();
  EXPECT(viewer != nullptr);
  EXPECT(atlas.is_building_viewer_open());
  if (!viewer) {
    std::filesystem::remove_all(tmp_data, ec);
    return 1;
  }

  // Deterministic: ignore any RP_ATLAS_MODELS_DIR in the caller's environment.
  viewer->set_models_override_root({});

  // U8c (#285): Open directly on the 3rd building (`velvet_salon`), NOT the 1st!
  viewer->set_reduced_motion(true);
  EXPECT(viewer->open_building(QStringLiteral("iron_conservatory"), QStringLiteral("velvet_salon"),
                               QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                               QStringLiteral("drafted")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_region_id() == QStringLiteral("iron_conservatory"));
  EXPECT(viewer->active_building_id() == QStringLiteral("velvet_salon"));
  EXPECT(viewer->catalog().buildings.size() == 3);  // Full region list preserved
  EXPECT(viewer->has_active_model());
  EXPECT(viewer->active_building_title().contains(QStringLiteral("Velvet Salon")));
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Overseer")));
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Drafted")));
  EXPECT(viewer->provenance_text().contains(QStringLiteral("nc_internal_only")));
  EXPECT(viewer->source_path_text().contains(QStringLiteral("velvet_salon.glb")));

  // Switch to a pending building (`academy_halls`) in the SAME region -> missing-model
  // placeholder names `Academy Halls` + expected path, while keeping all 3 buildings in the list.
  EXPECT(viewer->open_building(QStringLiteral("iron_conservatory"), QStringLiteral("academy_halls"),
                               QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                               QStringLiteral("drafted")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_halls"));
  EXPECT(viewer->catalog().buildings.size() == 3);
  EXPECT(!viewer->has_active_model());
  EXPECT(viewer->model_error().isEmpty());
  EXPECT(viewer->placeholder_headline().contains(QStringLiteral("Academy Halls")));
  EXPECT(viewer->placeholder_hint().contains(QStringLiteral("iron_conservatory/academy_halls.glb")));

  // Switch back to `academy_courtyard` (sibling with a `.glb`) and exercise presets + wireframe.
  EXPECT(viewer->select_building(QStringLiteral("academy_courtyard")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));
  EXPECT(viewer->has_active_model());

  // Info panel: triangles, LOD levels, footprint/height, provenance pill, stats.json rows.
  EXPECT(viewer->lighting_preset() == ab::LightingPreset::Dusk);  // default rig
  const auto& mi = viewer->model_info();
  EXPECT(mi.ok && mi.triangles > 0 && mi.lods.count() == 3);
  EXPECT(viewer->info_triangles_text().startsWith(QString::number(mi.triangles)));
  EXPECT(viewer->info_lods_text().contains(QStringLiteral("3 of 3 present")));
  EXPECT(viewer->info_lods_text().contains(QStringLiteral("LOD2  %1 tris").arg(mi.lod_triangles[2])));
  EXPECT(mi.lod_triangles[2] < mi.lod_triangles[0]);
  EXPECT(viewer->info_size_text().contains(QStringLiteral("footprint")) &&
         viewer->info_size_text().contains(QStringLiteral("tall")));
  EXPECT(viewer->info_provenance_text().contains(QStringLiteral("nc_internal_only")));
  EXPECT(viewer->info_stats_text().contains(QStringLiteral("academy_courtyard.stats.json")));
  EXPECT(viewer->info_stats_text().contains(QStringLiteral("27011")));
  EXPECT(viewer->info_stats_text().contains(QStringLiteral("20 × 18")));

  // velvet_salon: one LOD, no stats file.
  EXPECT(viewer->select_building(QStringLiteral("velvet_salon")));
  EXPECT(viewer->info_lods_text().contains(QStringLiteral("1 of 3 present")));
  EXPECT(viewer->info_lods_text().contains(QStringLiteral("LOD1  missing")));
  EXPECT(viewer->info_stats_text().contains(QStringLiteral("No stats.json")));

  // Dev override root: the staged velvet_salon wins and is labelled as a staged preview.
  viewer->set_models_override_root(staged_root);
  EXPECT(viewer->open_building(QStringLiteral("iron_conservatory"), QStringLiteral("velvet_salon")));
  EXPECT(viewer->provenance_text().contains(QStringLiteral("staged preview")));
  EXPECT(viewer->info_provenance_text().contains(QStringLiteral("RP_ATLAS_MODELS_DIR")));
  EXPECT(viewer->source_path_text().contains(QStringLiteral("$RP_ATLAS_MODELS_DIR/iron_conservatory")));
  viewer->set_models_override_root({});
  EXPECT(viewer->open_building(QStringLiteral("iron_conservatory"), QStringLiteral("velvet_salon")));
  EXPECT(viewer->provenance_text().contains(QStringLiteral("nc_internal_only")));

  // Smooth turntable: frame-rate independent, eased in, well under one turn per second.
  EXPECT(viewer->select_building(QStringLiteral("academy_courtyard")));
  viewer->set_reduced_motion(false);
  viewer->set_auto_rotate(true);
  EXPECT(viewer->auto_rotate());
  const double yaw0 = viewer->camera().yaw_deg;
  pump_for_ms(400);
  double turned = viewer->camera().yaw_deg - yaw0;
  if (turned < -180.0) turned += 360.0;
  EXPECT(turned > 0.0 && turned < 9.0 * 0.4 + 1.0);
  viewer->set_auto_rotate(false);
  viewer->set_reduced_motion(true);
  viewer->reset_camera();
  EXPECT(std::abs(viewer->camera().yaw_deg - viewer->camera().default_yaw_deg) < 1e-6);

  viewer->set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  EXPECT(viewer->lighting_preset() == rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  viewer->set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::Clay);
  EXPECT(viewer->lighting_preset() == rp::dashboard::atlas_buildings::LightingPreset::Clay);
  viewer->set_wireframe_enabled(true);
  EXPECT(viewer->wireframe_enabled());
  viewer->set_wireframe_enabled(false);
  viewer->reset_camera();
  QCoreApplication::processEvents();

  // U4: six camera presets snap yaw/pitch while reduced motion is on.
  viewer->set_reduced_motion(true);
  const double iso_yaw = viewer->camera().default_yaw_deg;
  const double iso_pitch = viewer->camera().default_pitch_deg;
  auto expect_view = [&](ab::CameraViewPreset preset, double yaw, double pitch) {
    viewer->set_camera_view_preset(preset);
    QCoreApplication::processEvents();
    EXPECT(std::abs(viewer->camera().yaw_deg - yaw) < 1e-6);
    EXPECT(std::abs(viewer->camera().pitch_deg - pitch) < 1e-6);
  };
  expect_view(ab::CameraViewPreset::Front, 0.0, 0.0);
  expect_view(ab::CameraViewPreset::Right, 90.0, 0.0);
  expect_view(ab::CameraViewPreset::Back, 180.0, 0.0);
  expect_view(ab::CameraViewPreset::Left, -90.0, 0.0);
  expect_view(ab::CameraViewPreset::Top, 0.0, ab::TurntableCamera3D::kMaxPitchDeg);
  expect_view(ab::CameraViewPreset::Iso, iso_yaw, iso_pitch);

  // Prev/next walks the visible sidebar list and wraps at the ends.
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));
  EXPECT(viewer->visible_building_card_count() == 3);
  EXPECT(!viewer->step_building(0));
  EXPECT(viewer->step_building(+1));
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_halls"));
  EXPECT(!viewer->has_active_model());
  EXPECT(viewer->step_building(+1));
  EXPECT(viewer->active_building_id() == QStringLiteral("velvet_salon"));
  EXPECT(viewer->has_active_model());
  EXPECT(viewer->step_building(-1));
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_halls"));
  EXPECT(viewer->step_building(-1));
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));
  EXPECT(viewer->step_building(-1));
  EXPECT(viewer->active_building_id() == QStringLiteral("velvet_salon"));
  EXPECT(viewer->step_building(+1));
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));

  // Sidebar filter narrows the cards. Prev/next then walks only the matches.
  viewer->set_building_filter(QStringLiteral("  VELVET  "));
  EXPECT(viewer->building_filter() == QStringLiteral("  VELVET  "));
  EXPECT(viewer->visible_building_card_count() == 1);
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));
  EXPECT(viewer->step_building(+1));
  EXPECT(viewer->active_building_id() == QStringLiteral("velvet_salon"));
  EXPECT(!viewer->step_building(+1));
  EXPECT(!viewer->step_building(-1));
  EXPECT(viewer->active_building_id() == QStringLiteral("velvet_salon"));
  viewer->set_building_filter(QStringLiteral("no-such-building"));
  EXPECT(viewer->visible_building_card_count() == 0);
  EXPECT(!viewer->step_building(+1));
  EXPECT(!viewer->step_building(-1));
  viewer->set_building_filter(QString());
  EXPECT(viewer->building_filter().isEmpty());
  EXPECT(viewer->visible_building_card_count() == 3);

  // Info panel collapses and expands again.
  EXPECT(viewer->is_info_panel_visible());
  viewer->set_info_panel_visible(false);
  EXPECT(!viewer->is_info_panel_visible());
  viewer->set_info_panel_visible(true);
  EXPECT(viewer->is_info_panel_visible());

  // Reload re-scans the region, keeps the active building, and sees a new GLB
  // plus a replaced mesh for the building that was already open.
  EXPECT(viewer->select_building(QStringLiteral("academy_courtyard")));
  const auto courtyard_glb = reg_dir / "academy_courtyard.glb";
  const int probe_before = ab::probe_gltf_file(courtyard_glb).triangle_count;
  EXPECT(viewer->model_info().triangles == probe_before);
  const auto size_before = viewer->catalog().buildings.size();
  EXPECT(ab::write_architectural_test_glb(reg_dir / "u4_reload_annex.glb", 2, &glb_err));
  EXPECT(ab::write_architectural_test_glb(courtyard_glb, 4, &glb_err));
  const int probe_after = ab::probe_gltf_file(courtyard_glb).triangle_count;
  EXPECT(probe_after > 0 && probe_after != probe_before);
  EXPECT(viewer->reload_current_region());
  QCoreApplication::processEvents();
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));
  EXPECT(viewer->has_active_model());
  EXPECT(viewer->catalog().buildings.size() == size_before + 1);
  EXPECT(ab::find_building_index(viewer->catalog(), "u4_reload_annex") >= 0);
  EXPECT(viewer->model_info().triangles == probe_after);
  EXPECT(viewer->visible_building_card_count() == static_cast<int>(size_before + 1));

  // Open on a building in an empty/inferred region (`sovereign_sanctum` / `sanctum_citadel`) ->
  // shows inferred/drafted confidence + clean missing-model placeholder naming `sanctum_citadel.glb`.
  EXPECT(viewer->open_building(
      QStringLiteral("sovereign_sanctum"), QStringLiteral("sanctum_citadel"),
      QStringLiteral("The Sovereign Sanctum"), QStringLiteral("inferred"), QStringLiteral("drafted"),
      QStringLiteral("Sanctum Citadel"), QStringLiteral("inferred"), QStringLiteral("drafted"),
      QStringLiteral("inferred from lore_bible.md §4")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_region_id() == QStringLiteral("sovereign_sanctum"));
  EXPECT(viewer->active_building_id() == QStringLiteral("sanctum_citadel"));
  EXPECT(!viewer->has_active_model());
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Inferred")));
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Drafted")));
  EXPECT(viewer->placeholder_headline().contains(QStringLiteral("Sanctum Citadel")));
  EXPECT(viewer->placeholder_hint().contains(
      QStringLiteral("sovereign_sanctum/sanctum_citadel.glb")));

  // Close the viewer cleanly; Atlas remains responsive.
  atlas.close_building_viewer();
  QCoreApplication::processEvents();
  EXPECT(!atlas.is_building_viewer_open());
  EXPECT(atlas.select_pin(QStringLiteral("eastern_empire"), false));

  std::filesystem::remove_all(tmp_data, ec);

  if (const char* cap = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR"); cap && cap[0]) {
    capture_real_models(QString::fromUtf8(cap), repo_root);
  }

  if (g_failures > 0) {
    std::cerr << "atlas_building_gui_smoke FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_building_gui_smoke PASSED (" << g_checks << " checks)\n";
  return 0;
}
