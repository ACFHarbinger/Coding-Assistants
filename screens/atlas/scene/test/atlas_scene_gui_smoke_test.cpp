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
#include <QImage>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>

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

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated;
  QApplication app(argc, argv);

  // 1. Empty placeholder scene viewport: render, breadcrumbs, camera mode, keyboard, deep-link.
  AtlasSceneViewport viewport;
  viewport.resize(960, 600);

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

  auto capture = [&](const QString& name) {
    const char* dir_env = std::getenv("RP_CAPTURE_SCREENSHOTS_DIR");
    const char* home = std::getenv("HOME");
    QString dir = dir_env && dir_env[0]
                      ? QString::fromUtf8(dir_env)
                      : QString::fromUtf8(home ? home : "") +
                            QStringLiteral("/RoguePlay-Data/screenshots/grok/lane30");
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
