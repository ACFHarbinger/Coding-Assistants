// Qt-free core unit tests for Maps-style continuous zoom into a placeholder scene (Lane 21).
#include <cmath>
#include <filesystem>
#include <iostream>
#include <string>

#include "scene_nav_model.hpp"
#include "scene_placement.hpp"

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
  check(lod_street.show_surroundings && lod_street.show_buildings && lod_street.building_lod == 1,
        "street LOD shows box+roof buildings");
  check(lod_scene.show_scene_placeholder && lod_scene.grid_spacing_meters < lod_street.grid_spacing_meters,
        "scene LOD finest grid");
  check(lod_scene.show_surroundings && lod_scene.show_buildings && lod_scene.building_lod == 0,
        "scene LOD full buildings");
  check(lod_district.show_buildings && lod_district.building_lod == 2 && !lod_district.show_surroundings,
        "district LOD boxes only");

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

  // 7. UV → metres placement, overlap, surroundings (lane 30).
  double east = 0.0;
  double south = 0.0;
  uv_to_east_south(0.885, 0.381, 0.887, 0.368, kStreetMetersPerUv, east, south);
  check(near(east, (0.885 - 0.887) * kStreetMetersPerUv, 1e-6), "east from du");
  check(near(south, (0.381 - 0.368) * kStreetMetersPerUv, 1e-6), "south from dv");

  BuildingSite a;
  a.id = "harbour";
  a.kind = "harbour_town";
  a.has_world_uv = true;
  a.world_u = 0.50;
  a.world_v = 0.50;
  a.footprint = footprint_for_kind("harbour_town");
  BuildingSite b = a;
  b.id = "temple";
  b.kind = "temple";
  b.world_u = 0.50;
  b.world_v = 0.50;
  b.footprint = footprint_for_kind("temple");
  std::vector<BuildingSite> clash{a, b};
  place_buildings(clash, 0.50, 0.50);
  check(clash[0].placed && clash[1].placed, "both clash sites place");
  check(!find_overlaps(clash).empty(), "identical UV footprints overlap");

  BuildingSite c = b;
  c.id = "far_temple";
  c.world_u = 0.52;
  std::vector<BuildingSite> ok{a, c};
  place_buildings(ok, 0.50, 0.50);
  check(find_overlaps(ok).empty(), "0.02 UV gap does not overlap at street scale");

  BuildingSite missing;
  missing.id = "ghost";
  missing.has_world_uv = false;
  std::vector<BuildingSite> unresolved{missing};
  place_buildings(unresolved, 0.5, 0.5);
  check(!unresolved[0].placed && unresolved[0].skip_reason == "missing world_uv",
        "missing world_uv is not invented");
  check(!all_coordinates_resolved(unresolved), "unresolved site fails completeness");

  const auto props = build_surroundings(ok);
  check(props.size() >= 8, "surroundings include ground, pavement, lamp, crates");
  bool has_ground = false;
  bool has_lamp = false;
  for (const auto& p : props) {
    if (p.kind == SurroundingKind::Ground) has_ground = true;
    if (p.kind == SurroundingKind::Lamp) has_lamp = true;
  }
  check(has_ground && has_lamp, "Kimi-style ground + lamp present");
  check(near(footprint_for_kind("harbour_town").east_m, 24.0, 1e-9), "harbour footprint");
  check(building_lod_for_level(AtlasZoomLevel::Scene) == BuildingLodTier::Full, "scene mesh LOD");

  const auto wm = std::filesystem::path(__FILE__).parent_path() / "../../../../.." /
                  "game" / "data" / "world_map" / "world_map.json";
  std::vector<BuildingSite> atlas;
  if (load_world_map_sites(wm, "", atlas) && !atlas.empty()) {
    check(!atlas.empty(), "world_map buildings load");
    bool all_uv = true;
    for (const auto& s : atlas) {
      if (!s.has_world_uv) all_uv = false;
    }
    check(all_uv, "every world_map building has world_uv");
    place_buildings(atlas, 0.5, 0.5);
    check(all_coordinates_resolved(atlas), "every building UV resolves to a placement");
    const auto hits = find_overlaps(atlas);
    check(hits.empty(), "no two Atlas buildings overlap at street scale");
  } else {
    check(false, "load shipped world_map.json buildings");
  }

  // GLB LOD for placed buildings: distance first, zoom tier as a floor, then the files on disk.
  {
    namespace ab = rp::dashboard::atlas_buildings;
    ab::LodSet full;
    full.levels[0] = "x.glb";
    full.levels[1] = "x_lod1.glb";
    full.levels[2] = "x_lod2.glb";
    ab::LodSet only0;
    only0.levels[0] = "y.glb";
    const int scene_floor = lod_for_level(AtlasZoomLevel::Scene, 7.5, t).building_lod;
    const int street_floor = lod_for_level(AtlasZoomLevel::Street, 6.0, t).building_lod;
    check(scene_floor == 0 && street_floor == 1, "tier floors: Scene 0, Street 1");
    check(scene_glb_lod(15.0, 6.0, scene_floor, full) == 0, "near building in Scene -> LOD0");
    check(scene_glb_lod(15.0, 6.0, street_floor, full) == 1, "Street tier floors near building at LOD1");
    check(scene_glb_lod(70.0, 6.0, scene_floor, full) == 1, "mid distance -> LOD1");
    check(scene_glb_lod(250.0, 6.0, scene_floor, full) == 2, "far -> LOD2");
    check(scene_glb_lod(250.0, 40.0, scene_floor, full) == 1, "huge building keeps LOD1 at 250 m");
    check(scene_glb_lod(250.0, 6.0, scene_floor, only0) == 0, "LOD0-only model stays LOD0");
    check(scene_glb_lod(15.0, 6.0, scene_floor, ab::LodSet{}) == -1, "no files -> box (-1)");
  }

  if (g_failures == 0) {
    std::cout << "atlas_scene_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_core_tests: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
