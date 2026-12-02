// Qt-free core unit tests for Maps-style continuous zoom into a placeholder scene (Lane 21).
#include <cmath>
#include <iostream>
#include <string>

#include "scene_nav_model.hpp"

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

bool near(double a, double b, double eps = 1e-4) {
  return std::fabs(a - b) <= eps;
}

}  // namespace

int main() {
  const ZoomThresholds t{};

  // 1. Zoom level classification & Scene<->Street hysteresis.
  check(classify_zoom_level(0.8, AtlasZoomLevel::World, t) == AtlasZoomLevel::World, "world band");
  check(classify_zoom_level(1.5, AtlasZoomLevel::World, t) == AtlasZoomLevel::Region, "region band");
  check(classify_zoom_level(3.2, AtlasZoomLevel::Region, t) == AtlasZoomLevel::District, "district band");
  check(classify_zoom_level(5.5, AtlasZoomLevel::District, t) == AtlasZoomLevel::Street, "street band");
  check(classify_zoom_level(7.0, AtlasZoomLevel::Street, t) == AtlasZoomLevel::Street,
        "below scene_enter stays Street");
  check(classify_zoom_level(7.3, AtlasZoomLevel::Street, t) == AtlasZoomLevel::Scene,
        "crossing scene_enter enters Scene");
  check(classify_zoom_level(6.9, AtlasZoomLevel::Scene, t) == AtlasZoomLevel::Scene,
        "hysteresis keeps Scene above scene_exit");
  check(classify_zoom_level(6.4, AtlasZoomLevel::Scene, t) == AtlasZoomLevel::Street,
        "below scene_exit returns to Street");

  AtlasZoomLevel parsed_lvl = AtlasZoomLevel::World;
  check(parse_zoom_level("DISTRICT", parsed_lvl) && parsed_lvl == AtlasZoomLevel::District,
        "parse_zoom_level case-insensitive");
  check(!parse_zoom_level("galaxy", parsed_lvl), "parse_zoom_level rejects unknown");

  // 2. Per-level LOD descriptors.
  const auto lod_world = lod_for_level(AtlasZoomLevel::World, 1.0, t);
  const auto lod_region = lod_for_level(AtlasZoomLevel::Region, 2.0, t);
  const auto lod_district = lod_for_level(AtlasZoomLevel::District, 3.8, t);
  const auto lod_street = lod_for_level(AtlasZoomLevel::Street, 6.0, t);
  const auto lod_scene = lod_for_level(AtlasZoomLevel::Scene, 7.5, t);
  check(lod_world.show_world_labels && !lod_world.show_scene_placeholder, "world LOD");
  check(lod_region.show_region_vignettes && !lod_region.show_district_grid, "region LOD");
  check(lod_district.show_district_grid && !lod_district.show_street_markers, "district LOD");
  check(lod_street.show_street_markers && !lod_street.show_scene_placeholder, "street LOD");
  check(lod_scene.show_scene_placeholder && lod_scene.grid_spacing_meters < lod_street.grid_spacing_meters,
        "scene LOD finest grid");

  // 3. Smooth cursor-anchored zoom invariant (wheel & pinch).
  SmoothZoomState sz;
  sz.sync(1.0);
  double pan_x = 120.0;
  double pan_y = 85.0;
  const double anchor_x = 410.0;
  const double anchor_y = 290.0;
  // World coordinate under cursor before zoom: (anchor - pan) / zoom.
  const double world_x_before = (anchor_x - pan_x) / sz.current_zoom;
  const double world_y_before = (anchor_y - pan_y) / sz.current_zoom;

  sz.add_wheel_delta(240.0, anchor_x, anchor_y, t);
  check(sz.active && sz.target_zoom > 1.0, "wheel activates smooth zoom");
  for (int i = 0; i < 60; ++i) {
    sz.step(0.016, pan_x, pan_y, t);
  }
  const double world_x_after = (anchor_x - pan_x) / sz.current_zoom;
  const double world_y_after = (anchor_y - pan_y) / sz.current_zoom;
  check(near(world_x_before, world_x_after, 1e-5) && near(world_y_before, world_y_after, 1e-5),
        "wheel smooth zoom preserves cursor anchor world point");

  sz.add_pinch_factor(1.4, anchor_x, anchor_y, t);
  for (int i = 0; i < 60; ++i) {
    sz.step(0.016, pan_x, pan_y, t);
  }
  check(near(world_x_before, (anchor_x - pan_x) / sz.current_zoom, 1e-5) &&
            near(world_y_before, (anchor_y - pan_y) / sz.current_zoom, 1e-5),
        "pinch smooth zoom preserves cursor anchor world point");

  // 4. Pan inertia: velocity smoothing, coasting, and exponential stop.
  PanInertiaState pi;
  pi.begin_drag();
  pi.sample_drag(40.0, -20.0, 0.016);
  pi.sample_drag(42.0, -18.0, 0.016);
  pi.release_drag();
  check(pi.coasting, "fast drag release starts coasting");
  double total_dx = 0.0;
  double total_dy = 0.0;
  int steps = 0;
  while (pi.coasting && steps < 400) {
    double dx = 0.0;
    double dy = 0.0;
    pi.step(0.016, dx, dy);
    total_dx += dx;
    total_dy += dy;
    ++steps;
  }
  check(!pi.coasting && steps > 5 && steps < 400, "pan inertia coasts and stops cleanly");
  check(total_dx > 50.0 && total_dy < -20.0, "pan inertia coasts in drag direction");

  // 5. Walk & Orbit 3D camera + perspective projection.
  SceneCamera cam;
  cam.reset();
  check(cam.mode == CameraMode::Orbit, "default camera is Orbit");
  const ProjectedPoint origin_proj = cam.project({0.0, 0.0, 0.0}, 800.0, 600.0);
  check(origin_proj.visible && near(origin_proj.x, 400.0, 1.0) && near(origin_proj.y, 300.0, 1.0),
        "orbit camera centers on origin");
  cam.orbit_or_look(45.0, 200.0);
  check(cam.pitch_deg <= 82.0, "orbit pitch clamped");
  cam.dolly(0.5);
  check(cam.distance >= 3.0 && cam.distance < 22.0, "orbit dolly zooms in");

  cam.toggle_mode();
  check(cam.mode == CameraMode::Walk, "toggle to Walk mode");
  const Vec3 before_walk = cam.eye_position();
  cam.move_walk(5.0, 0.0, 0.0);
  const Vec3 after_walk = cam.eye_position();
  check(std::hypot(after_walk.x - before_walk.x, after_walk.z - before_walk.z) > 4.9,
        "walk camera advances 5m");
  ProjectedPoint seg_a;
  ProjectedPoint seg_b;
  check(cam.project_segment({-10.0, 0.0, -20.0}, {10.0, 0.0, 20.0}, 800.0, 600.0, seg_a, seg_b),
        "near-plane segment clipping projects visible grid line");

  // 6. Breadcrumbs & Deep-Link round-trip.
  const auto crumbs = build_breadcrumbs(AtlasZoomLevel::Scene, "High City", "Harbour Ward", 0.52, 0.41, t);
  check(crumbs.size() == 5 && crumbs.front().level == AtlasZoomLevel::World &&
            crumbs.back().level == AtlasZoomLevel::Scene && crumbs.back().current,
        "scene breadcrumbs have 5 levels");
  check(crumbs[1].label == "High City" && crumbs[2].label == "Harbour Ward",
        "breadcrumb labels preserved");

  SceneLocationLink orig;
  orig.region_id = "high_city";
  orig.u = 0.5234;
  orig.v = 0.4125;
  orig.level = AtlasZoomLevel::Scene;
  orig.zoom = 7.5;
  orig.camera_mode = CameraMode::Walk;
  orig.yaw_deg = -42.5;
  orig.pitch_deg = 8.0;
  orig.distance = 18.5;

  const std::string uri = format_scene_deep_link(orig);
  SceneLocationLink parsed;
  check(parse_scene_deep_link(uri, parsed), "parse formatted deep-link");
  check(parsed.region_id == "high_city" && near(parsed.u, 0.5234, 1e-3) &&
            near(parsed.v, 0.4125, 1e-3) && parsed.level == AtlasZoomLevel::Scene &&
            parsed.camera_mode == CameraMode::Walk && near(parsed.yaw_deg, -42.5, 0.2),
        "deep-link round-trip values match");
  check(!parse_scene_deep_link("https://example.com/other?x=1", parsed),
        "reject non-atlas deep-link");
  check(!parse_scene_deep_link("rogueplay://atlas/scene?level=invalid", parsed),
        "reject invalid level in deep-link");

  if (g_failures == 0) {
    std::cout << "atlas_scene_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_core_tests: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
