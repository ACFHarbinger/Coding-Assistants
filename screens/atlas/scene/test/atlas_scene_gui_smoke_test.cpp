// Offscreen Qt 6 GUI smoke test for Maps-style continuous zoom into the empty
// placeholder scene (Lane 21).
#include "dashboard/util/isolated_settings.hpp"
#include "scene_viewport.hpp"

#ifdef RP_SCENE_TEST_HAS_MAP
#include "dashboard/screens/atlas/map/atlas_map_widget.hpp"
#endif

#include <QApplication>
#include <QKeyEvent>
#include <QLabel>
#include <QPixmap>
#include <QPushButton>
#include <QWheelEvent>

#include <QDir>
#include <QElapsedTimer>
#include <QImage>
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

using namespace rp::dashboard::atlas_scene;

namespace {

int g_checks = 0;
int g_failures = 0;

void check(bool cond, const std::string& label) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << label << "\n";
    ++g_failures;
  }
}

namespace ab = rp::dashboard::atlas_buildings;

// Mean absolute RGB difference between two equally sized images (0..255).
double image_diff(const QImage& a, const QImage& b) {
  if (a.size() != b.size() || a.isNull()) return 0.0;
  double sum = 0.0;
  int n = 0;
  for (int y = 0; y < a.height(); y += 3) {
    for (int x = 0; x < a.width(); x += 3) {
      const QColor ca = a.pixelColor(x, y), cb = b.pixelColor(x, y);
      sum += std::abs(ca.red() - cb.red()) + std::abs(ca.green() - cb.green()) +
             std::abs(ca.blue() - cb.blue());
      ++n;
    }
  }
  return n ? sum / (3.0 * n) : 0.0;
}

// Real GLBs in a throwaway data dir + override dir: discovery, LOD by distance, override
// precedence, box fallback. Never touches $ROGUE_PLAY_DATA.
void test_glb_buildings() {
  const auto tmp = std::filesystem::temp_directory_path() /
                   ("rp_scene_glb_" + std::to_string(QCoreApplication::applicationPid()));
  std::filesystem::remove_all(tmp);
  const auto data = tmp / "data";
  const auto over = tmp / "override";
  const auto reg = data / "atlas" / "models" / "test_region";
  std::string err;
  check(ab::write_architectural_test_glb(reg / "harbour_block.glb", 2, &err, 0), "write lod0");
  check(ab::write_architectural_test_glb(reg / "harbour_block_lod1.glb", 2, &err, 1), "write lod1");
  check(ab::write_architectural_test_glb(reg / "harbour_block_lod2.glb", 2, &err, 2), "write lod2");
  check(ab::write_architectural_test_glb(reg / "gallery_block.glb", 4, &err, 0), "write gallery");
  // Override dir holds a staged replacement for gallery_block only.
  check(ab::write_architectural_test_glb(over / "test_region" / "gallery_block.glb", 0, &err, 0),
        "write staged gallery");

  auto site = [](const char* id, const char* kind, double u, double v) {
    BuildingSite s;
    s.id = id;
    s.title = id;
    s.kind = kind;
    s.has_world_uv = true;
    s.world_u = u;
    s.world_v = v;
    s.footprint = footprint_for_kind(kind);
    return s;
  };

  AtlasSceneViewport vp;
  vp.resize(800, 500);
  vp.set_data_root(data);
  vp.set_models_override_root({});
  vp.enter_location("test_region", "Test Region", 0.5, 0.5, 7.5);
  vp.set_sites({site("harbour_block", "harbour_town", 0.5, 0.5),
                site("gallery_block", "gallery", 0.504, 0.5),
                site("no_model_yet", "salon", 0.5, 0.504)});
  check(vp.placed_building_count() == 3, "glb: three sites placed");
  check(vp.glb_building_count() == 2, "glb: two sites resolve a GLB, one keeps the box");
  check(vp.site_models().size() == 3 && vp.site_models()[0].lods.count() == 3,
        "glb: harbour_block has LOD0/1/2 on disk");
  check(vp.site_models()[1].lods.count() == 1, "glb: gallery_block has LOD0 only");
  check(!vp.site_models()[2].mesh_ok, "glb: missing model falls back to box");
  check(vp.site_models()[1].provenance == ab::ProvenanceKind::NcInternalOnly,
        "glb: without override the data-dir model is used");

  // Close orbit on the harbour block -> LOD0; far orbit -> LOD2; Street tier floors at LOD1.
  auto& cam = vp.mutable_camera();
  cam.mode = CameraMode::Orbit;
  cam.target = {0.0, 2.0, 0.0};
  cam.distance = 18.0;
  check(vp.current_lod_for("harbour_block") == 0, "glb: close camera picks LOD0");
  cam.distance = 70.0;
  check(vp.current_lod_for("harbour_block") == 1, "glb: mid camera picks LOD1");
  cam.distance = 160.0;
  check(vp.current_lod_for("harbour_block") == 2, "glb: far camera picks LOD2");
  check(vp.current_lod_for("gallery_block") == 0, "glb: only-LOD0 model stays on LOD0 when far");
  check(vp.current_lod_for("no_model_yet") == -1, "glb: box fallback reports -1");
  cam.distance = 18.0;
  vp.set_detail_level(AtlasZoomLevel::Street);
  check(vp.current_lod_for("harbour_block") == 1, "glb: Street tier never draws LOD0");
  vp.set_detail_level(AtlasZoomLevel::Scene);

  const QImage with_glb = vp.grab().toImage();
  check(vp.last_frame_triangles() > 0, "glb: paint drew mesh triangles");
  check(vp.findChildren<QLabel*>().last()->text().contains(QStringLiteral("2 GLB")),
        "glb: HUD counts GLB buildings");

  // Same scene with no data root: all boxes, image differs.
  vp.set_data_root(tmp / "empty");
  check(vp.glb_building_count() == 0, "glb: empty data root -> all boxes");
  const QImage boxes_only = vp.grab().toImage();
  check(vp.last_frame_triangles() == 0, "glb: box-only paint draws no mesh triangles");
  check(image_diff(with_glb, boxes_only) > 0.5, "glb: GLB render differs from box render");

  // Override root wins for the id it has, data dir still serves the rest.
  vp.set_data_root(data);
  vp.set_models_override_root(over);
  check(vp.glb_building_count() == 2, "override: still two GLB sites");
  check(vp.site_models()[1].provenance == ab::ProvenanceKind::StagedPreview,
        "override: staged gallery_block shadows the data-dir file");
  check(vp.site_models()[0].provenance == ab::ProvenanceKind::NcInternalOnly,
        "override: harbour_block still from the data dir");

  std::filesystem::remove_all(tmp);
}

// RP_CAPTURE_SCREENSHOTS_DIR set: render every region that has models in the real data dir
// (read-only) at a street view and a close view per GLB building.
void capture_real_data(const QString& dir) {
  const auto repo = std::filesystem::path(__FILE__).parent_path() / "../../../../..";
  const auto wm = repo / "game" / "data" / "world_map" / "world_map.json";
  const auto data = ab::resolve_default_data_root();
  const auto models = data / "atlas" / "models";
  std::error_code ec;
  if (!std::filesystem::is_directory(models, ec)) {
    std::cout << "capture: no " << models << ", skipped\n";
    return;
  }
  QDir().mkpath(dir);
  std::vector<std::string> regions;
  for (const auto& de : std::filesystem::directory_iterator(models, ec)) {
    if (de.is_directory() && de.path().filename().string()[0] != '_') {
      regions.push_back(de.path().filename().string());
    }
  }
  std::sort(regions.begin(), regions.end());
  for (const auto& region : regions) {
    std::vector<BuildingSite> sites;
    if (!load_world_map_sites(wm, region, sites) || sites.empty()) {
      std::cout << "capture: " << region << " has no world_map sites, skipped\n";
      continue;
    }
    const BuildingSite* anchor = nullptr;
    for (const auto& s : sites) {
      if (s.has_world_uv) {
        anchor = &s;
        break;
      }
    }
    if (!anchor) continue;
    AtlasSceneViewport vp;
    vp.resize(1280, 800);
    vp.set_world_map_path(wm);
    vp.set_data_root(data);
    vp.enter_location(QString::fromStdString(region), QString::fromStdString(region),
                      anchor->world_u, anchor->world_v, 7.5);
    const QString base = dir + QLatin1Char('/') + QString::fromStdString(region);
    vp.grab().save(base + QStringLiteral("_scene.png"));
    std::cout << "capture: " << region << " sites=" << vp.placed_building_count()
              << " glb=" << vp.glb_building_count() << " tris=" << vp.last_frame_triangles() << "\n";
    for (std::size_t i = 0; i < vp.sites().size(); ++i) {
      const auto& s = vp.sites()[i];
      const auto& sm = vp.site_models()[i];
      if (!s.placed || !sm.mesh_ok) continue;
      auto& cam = vp.mutable_camera();
      cam.mode = CameraMode::Orbit;
      cam.target = {s.east_m, sm.height_m * 0.45, s.south_m};
      cam.distance = std::max(9.0, sm.radius_m * 2.6);
      cam.yaw_deg = 28.0;
      cam.pitch_deg = 16.0;
      vp.update();
      QElapsedTimer paint_timer;
      paint_timer.start();
      vp.grab();
      const qint64 paint_ms = paint_timer.elapsed();
      const QString f = base + QLatin1Char('_') + QString::fromStdString(s.id) + QStringLiteral("_close.png");
      vp.grab().save(f);
      std::cout << "capture:   " << s.id << " lod=" << vp.current_lod_for(s.id)
                << " tris=" << vp.last_frame_triangles() << " h=" << sm.height_m
                << " r=" << sm.radius_m << " scale=" << sm.scale << " paint_ms=" << paint_ms << "\n";
      cam.yaw_deg = 208.0;  // opposite side: some blockouts face -Z
      vp.update();
      vp.grab().save(base + QLatin1Char('_') + QString::fromStdString(s.id) + QStringLiteral("_rear.png"));
      cam.yaw_deg = 28.0;
      cam.distance = std::max(120.0, sm.radius_m * 10.0);
      cam.pitch_deg = 22.0;
      vp.update();
      vp.grab().save(base + QLatin1Char('_') + QString::fromStdString(s.id) + QStringLiteral("_far.png"));
      std::cout << "capture:   " << s.id << " far lod=" << vp.current_lod_for(s.id)
                << " tris=" << vp.last_frame_triangles() << "\n";
    }
  }
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated;
  QApplication app(argc, argv);

  // Deterministic GLB checks use their own temp data root; the viewports below must not
  // pick up the developer's real models either.
  test_glb_buildings();
  const char* capture_dir = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR");
  if (capture_dir && capture_dir[0]) capture_real_data(QString::fromUtf8(capture_dir));

  // 1. Empty placeholder scene viewport: render, breadcrumbs, camera mode, keyboard, deep-link.
  AtlasSceneViewport viewport;
  viewport.resize(960, 600);
  viewport.set_data_root(std::filesystem::temp_directory_path() / "rp_scene_no_models");
  viewport.set_models_override_root({});

  std::vector<AtlasZoomLevel> lod_events;
  viewport.set_lod_hook([&](AtlasZoomLevel lvl, const LodDescriptor&, double) {
    lod_events.push_back(lvl);
  });

  viewport.enter_location("high_city", "High City", 0.52, 0.41, 7.5, "Harbour Ward");
  check(viewport.breadcrumbs().size() == 5, "viewport builds 5 breadcrumbs");
  check(!lod_events.empty() && lod_events.back() == AtlasZoomLevel::Scene,
        "viewport fires Scene LOD hook");
  check(!viewport.surroundings().empty(), "scene always has surroundings");
  check(!viewport.findChild<QLabel*>() ||
            !viewport.findChildren<QLabel*>().last()->text().contains(QStringLiteral("Empty Placeholder")),
        "HUD no longer says Empty Placeholder");

  BuildingSite harbour;
  harbour.id = "island_harbour_town";
  harbour.title = "Island Harbour Town";
  harbour.kind = "harbour_town";
  harbour.has_world_uv = true;
  harbour.world_u = 0.885;
  harbour.world_v = 0.381;
  harbour.footprint = footprint_for_kind("harbour_town");
  BuildingSite temple;
  temple.id = "hydrangea_temple";
  temple.title = "Hydrangea Temple";
  temple.kind = "temple";
  temple.has_world_uv = true;
  temple.world_u = 0.879;
  temple.world_v = 0.346;
  temple.footprint = footprint_for_kind("temple");
  viewport.enter_location("eastern_island_offshoot", "Island offshoot of the eastern empire",
                          0.885, 0.381, 7.5, "Harbour");
  viewport.set_sites({harbour, temple});
  check(viewport.placed_building_count() == 2, "injected harbour + temple place");
  check(find_overlaps(viewport.sites()).empty(), "injected pair does not overlap");

  // Offscreen paint succeeds and produces non-blank sky/ground image with buildings.
  const QPixmap snap = viewport.grab();
  check(!snap.isNull() && snap.width() == 960 && snap.height() == 600,
        "street scene renders offscreen");
  const QImage img = snap.toImage();
  check(img.pixelColor(480, 100) != img.pixelColor(480, 520),
        "sky and ground plane have distinct colours");

  // Box-fallback captures only when asked (ctest no longer writes into $HOME).
  auto capture = [&](const QString& name) {
    const char* dir_env = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR");
    if (!dir_env || !dir_env[0]) {
      viewport.grab();
      return;
    }
    const QString dir = QString::fromUtf8(dir_env) + QStringLiteral("/box_fallback");
    QDir().mkpath(dir);
    viewport.grab().save(dir + QLatin1Char('/') + name);
  };
  capture(QStringLiteral("eastern_island_offshoot_scene.png"));
  viewport.set_detail_level(AtlasZoomLevel::Street);
  capture(QStringLiteral("eastern_island_offshoot_street.png"));
  viewport.set_detail_level(AtlasZoomLevel::Scene);

  BuildingSite court;
  court.id = "academy_courtyard";
  court.title = "Academy Courtyard";
  court.kind = "courtyard";
  court.has_world_uv = true;
  court.world_u = 0.581;
  court.world_v = 0.254;
  court.footprint = footprint_for_kind("courtyard");
  viewport.enter_location("iron_conservatory", "The Iron Conservatory", 0.581, 0.254, 7.5);
  viewport.set_sites({court});
  capture(QStringLiteral("iron_conservatory_scene.png"));
  viewport.set_detail_level(AtlasZoomLevel::Street);
  capture(QStringLiteral("iron_conservatory_street.png"));
  viewport.set_detail_level(AtlasZoomLevel::Scene);

  BuildingSite hall;
  hall.id = "gallery_hall";
  hall.title = "Gallery Hall";
  hall.kind = "gallery";
  hall.has_world_uv = true;
  hall.world_u = 0.589;
  hall.world_v = 0.278;
  hall.footprint = footprint_for_kind("hall");
  viewport.enter_location("quicksilver_gallery", "Quicksilver Gallery", 0.589, 0.278, 7.5);
  viewport.set_sites({hall});
  capture(QStringLiteral("quicksilver_gallery_scene.png"));
  viewport.set_detail_level(AtlasZoomLevel::Street);
  capture(QStringLiteral("quicksilver_gallery_street.png"));
  viewport.set_detail_level(AtlasZoomLevel::Scene);

  viewport.enter_location("high_city", "High City", 0.52, 0.41, 7.5, "Harbour Ward");
  viewport.set_sites({harbour, temple});

  // Toggle Walk / Orbit via Tab key.
  check(viewport.camera_mode() == CameraMode::Orbit, "starts in Orbit mode");
  QKeyEvent tab_ev(QEvent::KeyPress, Qt::Key_Tab, Qt::NoModifier);
  QApplication::sendEvent(&viewport, &tab_ev);
  check(viewport.camera_mode() == CameraMode::Walk, "Tab toggles to Walk mode");

  // Walk forward via W key.
  const Vec3 before_w = viewport.camera().eye_position();
  QKeyEvent w_ev(QEvent::KeyPress, Qt::Key_W, Qt::NoModifier);
  QApplication::sendEvent(&viewport, &w_ev);
  const Vec3 after_w = viewport.camera().eye_position();
  check(std::hypot(after_w.x - before_w.x, after_w.z - before_w.z) > 0.5,
        "W key moves camera in Walk mode");

  // Deep-link round-trip from live viewport.
  const QString uri = viewport.current_deep_link();
  SceneLocationLink parsed;
  check(parse_scene_deep_link(uri.toStdString(), parsed) &&
            parsed.region_id == "high_city" && parsed.camera_mode == CameraMode::Walk,
        "viewport deep-link parses back cleanly");

  // Esc steps back out to map.
  double exited_zoom = -1.0;
  QObject::connect(&viewport, &AtlasSceneViewport::exit_to_map_requested,
                   [&](double z) { exited_zoom = z; });
  QKeyEvent esc_ev(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&viewport, &esc_ev);
  check(exited_zoom > 4.0 && exited_zoom < 7.0, "Esc exits placeholder scene back to Street zoom");

  // Clicking World breadcrumb emits breadcrumb_clicked + exit_to_map_requested(1.0).
  int crumb_level = -1;
  QObject::connect(&viewport, &AtlasSceneViewport::breadcrumb_clicked,
                   [&](int lvl, double) { crumb_level = lvl; });
  for (QPushButton* btn : viewport.findChildren<QPushButton*>()) {
    if (btn->text() == QStringLiteral("World")) {
      btn->click();
      break;
    }
  }
  check(crumb_level == static_cast<int>(AtlasZoomLevel::World) && std::fabs(exited_zoom - 1.0) < 0.05,
        "World breadcrumb exits to World zoom");

#ifdef RP_SCENE_TEST_HAS_MAP
  // 2. Map continuous zoom thresholds -> LOD hook -> enter_scene_requested.
  rp::dashboard::atlas::AtlasMapWidget map;
  map.resize(800, 600);
  map.set_animations_enabled(false);  // deterministic immediate wheel stepping

  std::vector<AtlasZoomLevel> map_lod_levels;
  map.set_lod_hook([&](AtlasZoomLevel lvl, const LodDescriptor&, double) {
    map_lod_levels.push_back(lvl);
  });

  bool entered_scene = false;
  double scene_zoom = 0.0;
  QObject::connect(&map, &rp::dashboard::atlas::AtlasMapWidget::enter_scene_requested,
                   [&](const QString&, double, double, double z) {
                     entered_scene = true;
                     scene_zoom = z;
                   });

  // Start at 6.5x (Street) and scroll in once to cross 7.2x (Scene).
  rp::dashboard::atlas::MapView v;
  v.zoom = 6.5;
  v.pan_x = 0.0;
  v.pan_y = 0.0;
  map.set_view_state(v);
  check(map.current_zoom_level() == AtlasZoomLevel::Street, "map at 6.5x is Street level");

  QWheelEvent wheel_in(QPointF(400.0, 300.0), QPointF(400.0, 300.0), QPoint(0, 0), QPoint(0, 240),
                       Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false);
  QApplication::sendEvent(&map, &wheel_in);
  check(entered_scene && scene_zoom >= 7.2, "scrolling past 7.2x emits enter_scene_requested");
  check(!map_lod_levels.empty() && map_lod_levels.back() == AtlasZoomLevel::Scene,
        "map LOD hook reached Scene level");
#endif

  if (g_failures == 0) {
    std::cout << "atlas_scene_gui_smoke_test: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_gui_smoke_test: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
