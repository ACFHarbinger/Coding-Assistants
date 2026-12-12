// Qt-free core unit tests for Maps-style continuous zoom (Lane 21) and street-scene
// placement: model footprints, overlaps, surroundings and framing (lane 30).
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

#include <fstream>

#include "screens/atlas/buildings/atlas_building_mesh.hpp"
#include "screens/atlas/buildings/atlas_building_model.hpp"
#include "screens/atlas/scene/scene_models.hpp"
#include "screens/atlas/scene/scene_nav_model.hpp"
#include "screens/atlas/scene/scene_placement.hpp"
#include "support/host_repo.hpp"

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

BuildingSite make_site(const std::string& id, const std::string& kind, double east, double south,
                       const Footprint& fp) {
  BuildingSite s;
  s.id = id;
  s.title = id;
  s.kind = kind;
  s.has_world_uv = true;
  s.east_m = east;
  s.south_m = south;
  s.footprint = fp;
  s.placed = true;
  return s;
}

bool inside_open(double x, double z, const Aabb2& b) {
  constexpr double kEps = 1e-6;
  return x > b.min_x + kEps && x < b.max_x - kEps && z > b.min_z + kEps && z < b.max_z - kEps;
}

// Every prop keeps kOverlapPaddingM clear of every placed footprint; every path (sampled
// over its full rectangle) stays outside every footprint grown by the same padding.
bool surroundings_clear(const std::vector<BuildingSite>& sites,
                        const std::vector<SurroundingPiece>& props, std::string* why = nullptr) {
  for (const auto& p : props) {
    for (const auto& s : sites) {
      if (!s.placed) continue;
      const Aabb2 fb = site_aabb(s);
      if (p.kind != SurroundingKind::Path) {
        if (aabb_separation(piece_aabb(p), fb) < kOverlapPaddingM - 1e-9) {
          if (why) *why = surrounding_kind_id(p.kind) + " inside " + s.id;
          return false;
        }
        continue;
      }
      const Aabb2 grown{fb.min_x - kOverlapPaddingM, fb.min_z - kOverlapPaddingM,
                        fb.max_x + kOverlapPaddingM, fb.max_z + kOverlapPaddingM};
      const double yr = p.yaw_deg * 3.141592653589793 / 180.0;
      const double c = std::cos(yr);
      const double sn = std::sin(yr);
      for (double u : {-p.w * 0.5, 0.0, p.w * 0.5}) {
        for (double t = -p.d * 0.5; t <= p.d * 0.5 + 1e-9; t += 0.1) {
          const double x = p.x + c * u + sn * t;
          const double z = p.z - sn * u + c * t;
          if (inside_open(x, z, grown)) {
            if (why) *why = "path runs into " + s.id;
            return false;
          }
        }
      }
    }
  }
  return true;
}

// The far end of a path piece (the end away from the corner pad at `pad_x, pad_z`).
void path_far_end(const SurroundingPiece& p, double pad_x, double pad_z, double& x, double& z) {
  const double yr = p.yaw_deg * 3.141592653589793 / 180.0;
  const double ax = p.x + std::sin(yr) * p.d * 0.5;
  const double az = p.z + std::cos(yr) * p.d * 0.5;
  const double bx = p.x - std::sin(yr) * p.d * 0.5;
  const double bz = p.z - std::cos(yr) * p.d * 0.5;
  const bool a_far = std::hypot(ax - pad_x, az - pad_z) > std::hypot(bx - pad_x, bz - pad_z);
  x = a_far ? ax : bx;
  z = a_far ? az : bz;
}

double point_box_distance(double x, double z, const Aabb2& b) {
  const double dx = std::max({b.min_x - x, 0.0, x - b.max_x});
  const double dz = std::max({b.min_z - z, 0.0, z - b.max_z});
  return std::hypot(dx, dz);
}

// Projects the 8 corners of a site's footprint box with the framing's Orbit camera; true when
// every corner lands inside a w × h viewport. `frac_h` gets the box's screen height fraction.
bool framing_shows_site(const SceneFraming& f, const BuildingSite& s, double w, double h,
                        double* frac_h = nullptr) {
  SceneCamera cam;
  cam.reset();
  cam.target = {f.target_x, f.target_y, f.target_z};
  cam.distance = f.distance;
  cam.yaw_deg = f.yaw_deg;
  cam.pitch_deg = f.pitch_deg;
  const Aabb2 b = site_aabb(s);
  double top = 1e9;
  double bottom = -1e9;
  bool all_in = true;
  for (double x : {b.min_x, b.max_x}) {
    for (double y : {0.0, s.footprint.height_m}) {
      for (double z : {b.min_z, b.max_z}) {
        const ProjectedPoint p = cam.project({x, y, z}, w, h);
        if (!p.visible || p.x < 0.0 || p.x > w || p.y < 0.0 || p.y > h) all_in = false;
        top = std::min(top, p.y);
        bottom = std::max(bottom, p.y);
      }
    }
  }
  if (frac_h) *frac_h = (bottom - top) / h;
  return all_in;
}

// True when the 8 corners of `b` × [y0, y1] project inside a w × h view with the framing's camera.
bool framing_shows_box(const SceneFraming& f, const Aabb2& b, double y0, double y1, double w,
                       double h) {
  SceneCamera cam;
  cam.reset();
  cam.target = {f.target_x, f.target_y, f.target_z};
  cam.distance = f.distance;
  cam.yaw_deg = f.yaw_deg;
  cam.pitch_deg = f.pitch_deg;
  for (double x : {b.min_x, b.max_x}) {
    for (double y : {y0, y1}) {
      for (double z : {b.min_z, b.max_z}) {
        const ProjectedPoint p = cam.project({x, y, z}, w, h);
        if (!p.visible || p.x < 0.0 || p.x > w || p.y < 0.0 || p.y > h) return false;
      }
    }
  }
  return true;
}

// LOD0 sizes of the current model generation (metres: east × south × height), measured from
// the staged GLBs (stats.json footprint_metres / height_metres, 2026-12-02). A fixture, so the
// test does not read the gitignored temp/ tree. The heights are above-ground heights, which
// is what the scene now takes from the mesh too (a sunk skirt below y = 0 is not counted).
// It checks the placement code against one known generation. The models on disk now, through
// the scene's own resolver (LOD0 grown by LOD1/LOD2), are checked by
// atlas_scene_live_models_tests, which fails when a model or a new site makes footprints overlap.
struct MeasuredModel {
  const char* id;
  const char* kind;
  double x_m;
  double z_m;
  double h_m;
};
constexpr MeasuredModel kMeasured[] = {
    {"dead_capital", "ruins", 29.50, 27.05, 9.92},
    {"gothic_spires", "spires", 25.81, 27.98, 36.25},
    {"weathered_torii", "shrine_gate", 19.54, 23.63, 11.27},
    {"island_harbour_town", "harbour_town", 29.67, 27.48, 13.22},
    {"hydrangea_temple", "temple", 24.55, 22.55, 10.01},
    {"sanctum_citadel", "citadel", 38.00, 42.01, 36.90},
    {"alchemist_villa", "villa", 32.84, 22.72, 20.51},
    {"academy_courtyard", "courtyard", 28.40, 28.40, 11.40},
    {"academy_halls", "academy", 37.00, 19.50, 34.85},
    {"velvet_salon", "salon", 19.60, 21.20, 15.95},
    {"gallery_hall", "gallery", 39.00, 28.00, 17.00},
    {"annex_compound", "compound", 37.41, 33.29, 13.45},
    {"sparring", "hall", 27.73, 20.44, 14.80},
};

const MeasuredModel* measured_for(const std::string& id) {
  for (const auto& m : kMeasured) {
    if (id == m.id) return &m;
  }
  return nullptr;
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
  check(!parsed.has_walk_pos && uri.find("wx=") == std::string::npos,
        "Walk link without a position carries none");
  orig.has_walk_pos = true;
  orig.walk_x = -12.25;
  orig.walk_z = 31.5;
  SceneLocationLink walk_parsed;
  check(parse_scene_deep_link(format_scene_deep_link(orig), walk_parsed) &&
            walk_parsed.has_walk_pos && near(walk_parsed.walk_x, -12.25, 0.051) &&
            near(walk_parsed.walk_z, 31.5, 1e-9),
        "Walk link round-trips the eye position (wx/wz)");
  orig.camera_mode = CameraMode::Orbit;
  check(format_scene_deep_link(orig).find("wx=") == std::string::npos,
        "Orbit link does not write a walk position");
  check(parse_scene_deep_link("rogueplay://atlas/scene?cam=walk&wx=3", walk_parsed) &&
            !walk_parsed.has_walk_pos,
        "half a walk position is ignored");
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
  check(has_ground && has_lamp, "street-corner ground + lamp present");
  check(near(footprint_for_kind("harbour_town").east_m, 30.0, 1e-9) &&
            near(footprint_for_kind("harbour_town").south_m, 28.0, 1e-9),
        "harbour kind footprint is the new-generation 30 x 28 m");
  check(building_lod_for_level(AtlasZoomLevel::Scene) == BuildingLodTier::Full, "scene mesh LOD");

  // 8. Footprints from model bounds (asymmetric, yawed), stats, kind fallback.
  {
    // dead_capital LOD0 bounds: not centred on the model origin.
    const ModelBounds dc{-14.606, 0.0, -13.652, 14.894, 9.924, 13.4};
    check(dc.valid(), "real bounds are valid");
    const Footprint f0 = footprint_from_bounds(dc, 0.0);
    check(near(f0.east_m, 29.5) && near(f0.south_m, 27.052) && near(f0.height_m, 9.924),
          "yaw 0: footprint is the bounds extent");
    const Footprint f90 = footprint_from_bounds(dc, 90.0);
    check(f90.east_m == f0.south_m && f90.south_m == f0.east_m, "yaw 90 swaps axes exactly");
    const Footprint fm90 = footprint_from_bounds(dc, -90.0);
    const Footprint f270 = footprint_from_bounds(dc, 270.0);
    check(fm90.east_m == f0.south_m && f270.east_m == f0.south_m, "yaw -90 / 270 swap too");
    const Footprint f180 = footprint_from_bounds(dc, 180.0);
    check(f180.east_m == f0.east_m && f180.south_m == f0.south_m, "yaw 180 keeps axes");
    const Footprint f45 = footprint_from_bounds(dc, 45.0);
    const double diag = (29.5 + 27.052) * std::sqrt(0.5);
    check(near(f45.east_m, diag, 1e-6) && near(f45.south_m, diag, 1e-6),
          "yaw 45 gives the rotated AABB");
    const Footprint f30 = footprint_from_bounds(dc, 30.0);
    check(near(f30.east_m, 29.5 * std::cos(0.5235987755982988) + 27.052 * 0.5, 1e-6) &&
              near(f30.south_m, 29.5 * 0.5 + 27.052 * std::cos(0.5235987755982988), 1e-6),
          "yaw 30 rotated AABB");
    const ModelBounds raised{-2.0, 1.5, -3.0, 4.0, 9.5, 1.0};  // floor above y = 0, off-centre
    const Footprint fr = footprint_from_bounds(raised, 0.0);
    check(near(fr.east_m, 6.0) && near(fr.south_m, 4.0) && near(fr.height_m, 8.0),
          "off-centre bounds: extent, height from min_y");
    const ModelFit fit = fit_model(raised);
    check(near(fit.centre_x, 1.0) && near(fit.centre_z, -1.0) && near(fit.floor_y, 1.5) &&
              fit.scale == 1.0 && near(fit.height_m, 8.0) &&
              near(fit.radius_m, 0.5 * std::sqrt(36.0 + 64.0 + 16.0)),
          "fit centres the bounds on the site, floor on the ground, scale 1");
    const ModelBounds flat{-1.0, 0.0, 2.0, 1.0, 0.0, 2.0};
    check(!flat.valid(), "zero-depth bounds are not valid");

    // Ground at model y = 0 with a sunk rock skirt (annex_compound LOD0: min y -1.28, top
    // 13.45 = stats height_metres): the skirt stays buried, the height is above ground.
    const ModelBounds annex{-18.705, -1.28, -16.643, 18.705, 13.45, 16.644};
    check(model_ground_y(annex) == 0.0, "sunk skirt: ground stays at model y = 0");
    const ModelFit annex_fit = fit_model(annex);
    check(annex_fit.floor_y == 0.0 && near(annex_fit.height_m, 13.45),
          "sunk skirt: not lifted, height 13.45 m (the stats height), not 14.73 m");
    check(near(footprint_from_bounds(annex, 0.0).height_m, 13.45) &&
              near(footprint_from_bounds(annex, 0.0).east_m, 37.41),
          "sunk skirt: footprint height above ground, full x/z extent");
    // A model centred on its origin (half below y = 0) is not "sunk": it stands on its base.
    const ModelBounds centred{-5.0, -10.0, -5.0, 5.0, 10.0, 5.0};
    check(model_ground_y(centred) == -10.0 && near(fit_model(centred).height_m, 20.0),
          "centred model stands on its lowest point");
    check(model_ground_y({-1.0, -2.0, -1.0, 1.0, -0.5, 1.0}) == -2.0,
          "model wholly below y = 0 stands on its lowest point");

    // Bounds union (LOD1 wider than LOD0 on one side) and the plausibility cap.
    const ModelBounds lod0{-13.865, -1.235, -10.2, 13.865, 14.8, 10.2};
    const ModelBounds lod1{-14.188, -1.079, -10.0, 13.5, 14.6, 10.3};
    const ModelBounds u = merge_bounds(lod0, lod1);
    check(u.min_x == -14.188 && u.max_x == 13.865 && u.min_y == -1.235 && u.max_y == 14.8 &&
              u.min_z == -10.2 && u.max_z == 10.3,
          "merge_bounds is the per-axis union");
    check(dc.plausible() && !ModelBounds{-1475.0, 0.0, -1352.0, 1475.0, 99.0, 1352.0}.plausible() &&
              ModelBounds{-1475.0, 0.0, -1352.0, 1475.0, 99.0, 1352.0}.valid(),
          "a 2950 m model (unit slip) is valid but not plausible");

    // Drawn 1:1: every bounds corner placed through model_placement lands exactly on the
    // site's footprint box (yaw 0 and 90), or inside it (yaw 45); the ground goes to y = 0.
    for (const double yaw : {0.0, 90.0, -90.0, 180.0, 45.0}) {
      BuildingSite s = make_site("dc", "ruins", 12.0, -7.0, Footprint{});
      s.yaw_deg = yaw;
      FootprintEvidence ev;
      ev.has_mesh_bounds = true;
      ev.mesh_bounds = annex;
      resolve_footprint(s, ev);
      const ModelPlacement mp = model_placement(s, fit_model(annex));
      const Aabb2 box = site_aabb(s);
      double lo_x = 1e9, hi_x = -1e9, lo_z = 1e9, hi_z = -1e9, lo_y = 1e9, hi_y = -1e9;
      for (double x : {annex.min_x, annex.max_x}) {
        for (double y : {annex.min_y, 0.0, annex.max_y}) {
          for (double z : {annex.min_z, annex.max_z}) {
            const Vec3 wpt = mp.apply(x, y, z);
            lo_x = std::min(lo_x, wpt.x);
            hi_x = std::max(hi_x, wpt.x);
            lo_y = std::min(lo_y, wpt.y);
            hi_y = std::max(hi_y, wpt.y);
            lo_z = std::min(lo_z, wpt.z);
            hi_z = std::max(hi_z, wpt.z);
          }
        }
      }
      const std::string tag = " (yaw " + std::to_string(static_cast<int>(yaw)) + ")";
      if (yaw == 45.0) {
        // The turned box's corners touch the rotated AABB on every side.
        check(near(lo_x, box.min_x, 1e-6) && near(hi_x, box.max_x, 1e-6) &&
                  near(lo_z, box.min_z, 1e-6) && near(hi_z, box.max_z, 1e-6),
              "placed mesh corners span the rotated footprint" + tag);
      } else {
        check(near(lo_x, box.min_x, 1e-9) && near(hi_x, box.max_x, 1e-9) &&
                  near(lo_z, box.min_z, 1e-9) && near(hi_z, box.max_z, 1e-9),
              "placed mesh bounds equal the footprint box" + tag);
      }
      check(near(lo_y, -1.28) && near(hi_y, s.footprint.height_m) && near(mp.apply(0, 0, 0).y, 0.0),
            "model ground on the street, skirt below it, top at the footprint height" + tag);
    }
    // Scaled placement would not match: a 0.5 scale halves the drawn width (the old shrink).
    {
      BuildingSite s = make_site("dc", "ruins", 0.0, 0.0, Footprint{});
      ModelFit shrunk = fit_model(annex);
      shrunk.scale = 0.5;
      const Vec3 a = model_placement(s, shrunk).apply(annex.min_x, 0.0, 0.0);
      const Vec3 b = model_placement(s, shrunk).apply(annex.max_x, 0.0, 0.0);
      check(near(b.x - a.x, 0.5 * 37.41, 1e-6), "placement honours a scale (so 1:1 is tested)");
    }

    // A mesh far larger than its kind footprint keeps scale 1 and gets its own footprint.
    BuildingSite big = make_site("sanctum_citadel", "salon", 0.0, 0.0, footprint_for_kind("salon"));
    FootprintEvidence mesh_ev;
    mesh_ev.has_mesh_bounds = true;
    mesh_ev.mesh_bounds = {-19.0, 0.0, -21.0, 19.0, 36.9, 21.0};
    mesh_ev.has_stats_size = true;
    mesh_ev.stats_x_m = 5.0;
    mesh_ev.stats_z_m = 5.0;
    check(resolve_footprint(big, mesh_ev) == FootprintSource::Mesh &&
              big.footprint_source == FootprintSource::Mesh,
          "mesh bounds win over stats");
    check(near(big.footprint.east_m, 38.0) && near(big.footprint.south_m, 42.0) &&
              near(big.footprint.height_m, 36.9),
          "mesh footprint is the real 38 x 42 m, not the 20 x 21 m salon kind");
    {
      // Drawn at its own size: 38 m wide on screen-space metres, not shrunk to the 20 m kind.
      const ModelPlacement mp = model_placement(big, fit_model(mesh_ev.mesh_bounds));
      check(near(mp.apply(19.0, 0.0, 0.0).x - mp.apply(-19.0, 0.0, 0.0).x, 38.0, 1e-9),
            "model larger than its kind is placed 1:1 (38 m wide, not 20 m)");
    }
    FootprintEvidence absurd = mesh_ev;
    absurd.mesh_bounds = {-1475.0, 0.0, -1352.0, 1475.0, 99.0, 1352.0};
    absurd.stats_x_m = 29.5;
    absurd.stats_z_m = 27.05;
    absurd.stats_height_m = 9.92;
    check(resolve_footprint(big, absurd) == FootprintSource::Stats && near(big.footprint.east_m, 29.5),
          "implausible mesh bounds fall back to stats");
    absurd.stats_x_m = 2950.0;
    check(resolve_footprint(big, absurd) == FootprintSource::Kind &&
              near(big.footprint.east_m, footprint_for_kind("salon").east_m),
          "implausible stats fall back to the kind table");
    const Footprint given{11.0, 7.0, 5.0};
    check(resolve_footprint(big, FootprintEvidence{}, &given) == FootprintSource::Kind &&
              big.footprint.east_m == 11.0 && big.footprint.south_m == 7.0,
          "an injected fallback footprint is used as given when there is no model");
    resolve_footprint(big, mesh_ev, &given);
    check(near(big.footprint.east_m, 38.0), "mesh evidence still beats an injected fallback");

    BuildingSite turned = make_site("annex_compound", "compound", 0.0, 0.0, Footprint{});
    turned.yaw_deg = 90.0;
    FootprintEvidence stats_ev;
    stats_ev.has_mesh_bounds = true;
    stats_ev.mesh_bounds = flat;  // unreadable / degenerate mesh -> next source
    stats_ev.has_stats_size = true;
    stats_ev.stats_x_m = 37.41;
    stats_ev.stats_z_m = 33.29;
    stats_ev.stats_height_m = 13.45;
    check(resolve_footprint(turned, stats_ev) == FootprintSource::Stats,
          "invalid mesh bounds fall back to stats");
    check(near(turned.footprint.east_m, 33.29) && near(turned.footprint.south_m, 37.41) &&
              near(turned.footprint.height_m, 13.45),
          "stats footprint turned by yaw 90");
    stats_ev.stats_height_m = 0.0;
    resolve_footprint(turned, stats_ev);
    check(near(turned.footprint.height_m, footprint_for_kind("compound").height_m),
          "stats without height_metres uses the kind height");

    BuildingSite boxed = make_site("no_model", "academy", 0.0, 0.0, Footprint{1.0, 1.0, 1.0});
    check(resolve_footprint(boxed, FootprintEvidence{}) == FootprintSource::Kind,
          "no evidence -> kind table");
    check(near(boxed.footprint.east_m, 37.0) && near(boxed.footprint.south_m, 20.0),
          "kind fallback uses footprint_for_kind");
    FootprintEvidence bad_stats;
    bad_stats.has_stats_size = true;
    bad_stats.stats_x_m = -3.0;
    bad_stats.stats_z_m = 10.0;
    check(resolve_footprint(boxed, bad_stats) == FootprintSource::Kind,
          "non-positive stats size is ignored");
    boxed.yaw_deg = 90.0;
    resolve_footprint(boxed, FootprintEvidence{});
    check(near(boxed.footprint.east_m, 20.0) && near(boxed.footprint.south_m, 37.0),
          "kind fallback turned by yaw 90");

    std::vector<BuildingSite> mixed{big, turned, boxed};
    mixed.push_back(boxed);
    mixed.back().placed = false;  // unplaced sites are not counted
    const FootprintSourceCounts n = count_footprint_sources(mixed);
    check(n.mesh == 1 && n.stats == 1 && n.kind == 1, "footprint source counts");
    check(describe_footprint_sources(n) == "footprints 1 mesh · 1 stats · 1 kind",
          "footprint source summary text");
    check(footprint_source_id(FootprintSource::Mesh) == "mesh" &&
              footprint_source_id(FootprintSource::Stats) == "stats" &&
              footprint_source_id(FootprintSource::Kind) == "kind",
          "footprint source ids");
  }

  // 9. Overlaps are reported with the real footprints; nothing is scaled to hide them.
  {
    const Footprint thirty = footprint_from_bounds({-15.0, 0.0, -14.0, 15.0, 12.0, 14.0}, 0.0);
    std::vector<BuildingSite> pair{make_site("a", "ruins", 0.0, 0.0, thirty),
                                   make_site("b", "ruins", 20.0, 0.0, thirty)};
    const auto hits = find_overlaps(pair);
    check(hits.size() == 1 && hits[0].id_a == "a" && hits[0].id_b == "b" &&
              near(hits[0].overlap_m, 10.0, 1e-9),
          "30 m footprints 20 m apart overlap by 10 m");
    check(near(pair[0].footprint.east_m, 30.0) && near(pair[1].footprint.east_m, 30.0),
          "overlap check leaves footprints at full size");
    check(describe_overlaps(hits) == "1 overlap: a/b 10.0 m", "overlap status text");

    pair[1].east_m = 30.3;  // 0.3 m gap: closer than the 0.5 m padding
    const auto tight = find_overlaps(pair);
    check(tight.size() == 1 && near(tight[0].overlap_m, -0.3, 1e-9), "0.3 m gap is reported");
    check(describe_overlaps(tight) == "1 overlap: a/b gap 0.3 m", "gap status text");
    pair[1].east_m = 30.6;
    check(find_overlaps(pair).empty(), "0.6 m gap clears the 0.5 m padding");
    check(aabb_separation({0, 0, 2, 2}, {3, 0, 5, 2}) == 1.0 &&
              aabb_separation({0, 0, 2, 2}, {1, 1.5, 3, 3}) == -0.5,
          "aabb_separation: gap positive, interpenetration negative");

    std::vector<BuildingSite> crowd{make_site("a", "ruins", 0.0, 0.0, thirty),
                                    make_site("b", "ruins", 5.0, 0.0, thirty),
                                    make_site("c", "ruins", 10.0, 0.0, thirty)};
    const auto many = find_overlaps(crowd);
    check(many.size() == 3, "three mutually overlapping sites -> three pairs");
    check(describe_overlaps(many) == "3 overlaps: a/b 25.0 m, a/c 20.0 m, +1 more",
          "overlap summary lists two and counts the rest");
    check(describe_overlaps({}).empty(), "no overlaps -> empty text");
  }

  // 10. Street props and paths keep out of building footprints.
  {
    // No buildings: the corner stays at the origin with the trial's layout.
    const auto bare = build_surroundings({});
    check(!bare.empty() && bare[0].kind == SurroundingKind::Ground && bare[0].x == 0.0 &&
              bare[0].z == 0.0 && near(bare[0].w, kStreetCornerPadM),
          "no buildings: 20 m pad at the origin");

    // A real-size building on the origin and another 60 m east.
    const Footprint dc = footprint_from_bounds({-14.606, 0.0, -13.652, 14.894, 9.924, 13.4}, 0.0);
    const Footprint gallery{39.0, 28.0, 17.0};
    std::vector<BuildingSite> sites{make_site("dead_capital", "ruins", 0.0, 0.0, dc),
                                    make_site("gallery_hall", "gallery", 60.0, 0.0, gallery)};
    const auto props = build_surroundings(sites);
    std::string why;
    const bool props_ok = surroundings_clear(sites, props, &why);
    check(props_ok, "props/paths clear of footprints: " + why);
    check(!props.empty() && props[0].kind == SurroundingKind::Ground, "pad still placed");
    const double pad_x = props.empty() ? 0.0 : props[0].x;
    const double pad_z = props.empty() ? 0.0 : props[0].z;
    check(props.size() > 1 && pad_z > 20.0 && std::fabs(pad_x) < 1e-9,
          "corner nudged south off the building on the origin");
    int lamp = 0;
    for (const auto& p : props) {
      if (p.kind == SurroundingKind::Lamp) {
        ++lamp;
        check(near(p.x, pad_x + 4.1, 1e-9) && near(p.z, pad_z - 0.05, 1e-9),
              "props move with the corner");
      }
    }
    check(lamp == 1, "one lamp");
    // The path toward the gallery stops at its wall.
    bool gallery_path = false;
    for (const auto& p : props) {
      if (p.kind != SurroundingKind::Path) continue;
      double ex = 0.0;
      double ez = 0.0;
      path_far_end(p, pad_x, pad_z, ex, ez);
      const double to_gallery = point_box_distance(ex, ez, site_aabb(sites[1]));
      if (to_gallery < 3.0) {
        gallery_path = true;
        check(to_gallery >= kOverlapPaddingM - 1e-6, "path end stays outside the wall padding");
        check(p.d > 10.0, "path toward the gallery has real length");
      }
    }
    check(gallery_path, "a path reaches the gallery's footprint edge");

    // A building between the corner and a farther one blocks that path.
    std::vector<BuildingSite> blocked{
        make_site("near_block", "salon", 30.0, 0.0, Footprint{10.0, 10.0, 8.0}),
        make_site("far_block", "salon", 60.0, 0.0, Footprint{10.0, 10.0, 8.0})};
    const auto bp = build_surroundings(blocked);
    int paths = 0;
    for (const auto& p : bp) {
      if (p.kind == SurroundingKind::Path) ++paths;
    }
    check(bp[0].x == 0.0 && bp[0].z == 0.0, "free origin keeps the corner");
    check(paths == 1, "path behind another building is dropped");
    const bool blocked_ok = surroundings_clear(blocked, bp, &why);
    check(blocked_ok, "blocked case stays clear: " + why);

    // A diagonal path is turned (yaw) and still clear.
    std::vector<BuildingSite> diag{make_site("ne", "temple", 40.0, -40.0, Footprint{25.0, 23.0, 10.0})};
    const auto dp = build_surroundings(diag);
    bool turned_path = false;
    for (const auto& p : dp) {
      if (p.kind == SurroundingKind::Path && std::fabs(std::fabs(p.yaw_deg) - 135.0) < 1.0) {
        turned_path = true;
      }
    }
    check(turned_path, "path toward a north-east building is yawed 135 deg");
    const bool diag_ok = surroundings_clear(diag, dp, &why);
    check(diag_ok, "diagonal case stays clear: " + why);
  }

  // 11. Framing: real-size buildings fit the default view.
  {
    const Footprint citadel{38.0, 42.01, 36.9};
    std::vector<BuildingSite> one{make_site("sanctum_citadel", "citadel", 0.0, 0.0, citadel)};
    const auto props = build_surroundings(one);
    const SceneFraming f = frame_scene(one, props, 55.0, 1280.0 / 800.0);
    double frac = 0.0;
    check(f.framed_ids.size() == 1 && f.framed_ids[0] == "sanctum_citadel", "citadel framed");
    check(framing_shows_site(f, one[0], 1280.0, 800.0, &frac),
          "38 x 42 x 37 m citadel fits the 1280 x 800 view at the default framing");
    check(frac > 0.3 && frac <= 1.0 - 2.0 * kFrameMarginFrac + 1e-6,
          "citadel neither fills the view (keeps the margin) nor shrinks to a speck");
    check(f.distance < 110.0 && f.distance >= kFrameMinDistanceM,
          "framing distance stays below the map-exit distance");
    // The old fixed framing (38 m from the origin) clipped this building.
    SceneFraming old;
    old.target_y = 1.4;
    old.distance = 38.0;
    check(!framing_shows_site(old, one[0], 1280.0, 800.0), "old fixed framing overflowed");

    // Nothing near the origin: the nearest building within reach is framed.
    std::vector<BuildingSite> far{make_site("annex_compound", "compound", 70.0, -10.0,
                                            Footprint{37.41, 33.29, 13.45})};
    const auto far_props = build_surroundings(far);
    const SceneFraming ff = frame_scene(far, far_props, 55.0, 1.6);
    check(ff.framed_ids.size() == 1 && framing_shows_site(ff, far[0], 1280.0, 800.0),
          "nearest building within reach is framed with the corner");
    const SceneFraming none = frame_scene({}, build_surroundings({}), 55.0, 1.6);
    check(none.framed_ids.empty() && near(none.target_x, 0.0) && none.distance < 40.0,
          "no buildings: frame the corner pad");

    // Entering away from a building (the map's view-centre uv): whatever is framed is whole
    // on screen. Sweep three real sizes x 30-110 m x 8 directions (the old framing clipped
    // the pad or the building at the 100 m cap for entries 50-110 m out).
    const Footprint sizes[] = {{37.41, 33.29, 13.45}, {38.0, 42.01, 36.9}, {19.6, 21.2, 15.95}};
    int entries = 0;
    int whole = 0;
    int pad_framed = 0;
    std::string first_bad;
    for (const Footprint& fp : sizes) {
      for (const double r : {30.0, 50.0, 70.0, 90.0, 110.0}) {
        for (int k = 0; k < 8; ++k) {
          const double a = k * 45.0 * 3.141592653589793 / 180.0;
          std::vector<BuildingSite> one_b{
              make_site("b", "compound", r * std::sin(a), r * std::cos(a), fp)};
          const auto pr = build_surroundings(one_b);
          const SceneFraming fr = frame_scene(one_b, pr, 55.0, 1280.0 / 800.0);
          ++entries;
          bool ok = fr.distance <= kFrameMaxDistanceM + 1e-9;
          if (fr.framed_pad && !pr.empty()) {
            ok = ok && framing_shows_box(fr, piece_aabb(pr[0]), 0.0, 4.5, 1280.0, 800.0);
            ++pad_framed;
          }
          for (const auto& id : fr.framed_ids) {
            ok = ok && id == "b" && framing_shows_site(fr, one_b[0], 1280.0, 800.0);
          }
          ok = ok && (fr.framed_pad || !fr.framed_ids.empty());
          if (ok) {
            ++whole;
          } else if (first_bad.empty()) {
            first_bad = "r=" + std::to_string(r) + " dir=" + std::to_string(k * 45) +
                        " d=" + std::to_string(fr.distance);
          }
        }
      }
    }
    check(whole == entries, "every off-building entry frames its group whole (" +
                                std::to_string(whole) + "/" + std::to_string(entries) + " " +
                                first_bad + ")");
    check(pad_framed > 0 && pad_framed < entries,
          "near entries keep the pad in frame; far ones frame the building alone");
    {
      // 90 m north of the annex compound: too far for one view with the pad, so the
      // compound is framed alone and whole.
      std::vector<BuildingSite> far_n{
          make_site("annex_compound", "compound", 0.0, -90.0, Footprint{37.41, 33.29, 13.45})};
      const auto pr = build_surroundings(far_n);
      const SceneFraming fr = frame_scene(far_n, pr, 55.0, 1280.0 / 800.0);
      check(!fr.framed_pad && fr.framed_ids.size() == 1 &&
                framing_shows_site(fr, far_n[0], 1280.0, 800.0) && fr.distance < kFrameMaxDistanceM,
            "entry 90 m from the compound frames the compound alone, whole");
    }
  }

  // 11b. Draw order: buildings and standing props share one painter's order.
  {
    const Aabb2 citadel{-19.0, -21.0, 19.0, 21.0};
    const Aabb2 lamp{3.96, 31.86, 4.24, 32.14};  // 11 m in front of the south facade
    auto ord = painter_order({citadel, lamp}, 0.0, 60.0);
    check(ord.size() == 2 && ord[0] == 0 && ord[1] == 1, "eye south: lamp drawn after the facade");
    ord = painter_order({citadel, lamp}, 0.0, -60.0);
    check(ord[0] == 1 && ord[1] == 0, "eye north: the citadel covers the lamp behind it");
    ord = painter_order({citadel, lamp}, 80.0, 33.0);
    check(ord[0] == 0 && ord[1] == 1, "eye east at the lamp's latitude: lamp in front");
    // A prop whose centre is farther from the eye than the building's centre but that stands
    // in front of the wall: a centre-distance sort draws the wall over it.
    const Aabb2 long_wall{-50.0, -5.0, 50.0, 5.0};
    const Aabb2 crate{44.7, 7.7, 45.3, 8.3};
    ord = painter_order({long_wall, crate}, -40.0, 40.0);
    check(ord[0] == 0 && ord[1] == 1, "crate before a long wall is drawn after it");
    check(std::hypot(45.0 + 40.0, 8.0 - 40.0) > std::hypot(40.0, 40.0),
          "(the crate's centre is the farther one, so centre distance alone would fail)");
    // Overlapping boxes: nearer centre last. Three in a row: far to near.
    ord = painter_order({{0, 0, 10, 10}, {5, 5, 15, 15}}, 30.0, 30.0);
    check(ord[0] == 0 && ord[1] == 1, "overlapping boxes: nearer centre drawn last");
    ord = painter_order({{0, -2, 4, 2}, {20, -2, 24, 2}, {10, -2, 14, 2}}, 40.0, 0.0);
    check(ord.size() == 3 && ord[0] == 0 && ord[1] == 2 && ord[2] == 1, "row of three: far to near");
    check(painter_order({}, 0.0, 0.0).empty(), "nothing to order");
  }

  // 11c. Walk start: on the street-corner pad, clear of every footprint.
  {
    std::vector<BuildingSite> one{make_site("sanctum_citadel", "citadel", 0.0, 0.0,
                                            Footprint{38.0, 42.01, 36.9})};
    const auto props = build_surroundings(one);
    const Vec3 ws = walk_start_position(one, props);
    check(point_clear_of_sites(ws.x, ws.z, one), "walk start is outside the citadel");
    check(!point_clear_of_sites(0.0, 14.0, one),
          "(the old fixed walk spot (0, 14) is inside the real-size citadel)");
    const Aabb2 pad = piece_aabb(props[0]);
    check(ws.x > pad.min_x && ws.x < pad.max_x && ws.z > pad.min_z && ws.z < pad.max_z,
          "walk start stands on the street-corner pad");
    for (const auto& p : props) {
      if (p.kind == SurroundingKind::Ground || p.kind == SurroundingKind::Path) continue;
      const Aabb2 b = piece_aabb(p);
      check(!(ws.x >= b.min_x && ws.x <= b.max_x && ws.z >= b.min_z && ws.z <= b.max_z),
            "walk start is not inside a " + surrounding_kind_id(p.kind));
    }
    const Vec3 bare = walk_start_position(one, {});
    check(point_clear_of_sites(bare.x, bare.z, one), "no pad: walk start still clear of the citadel");
  }

  // 12. The shipped world_map with the measured model footprints: no overlaps anywhere, with
  // every region loaded together; entering at each building keeps props clear and frames it.
  const auto wm = std::filesystem::path(RP_ATLAS_REPO_ROOT) / "game" / "data" / "world_map" /
                  "world_map.json";
  std::vector<BuildingSite> atlas;
  if (!rp::dashboard::test::host_has_world_map(RP_ATLAS_REPO_ROOT)) {
    std::cout << "SKIPPED the shipped world_map checks: the host repository's game/data is not at "
              << RP_ATLAS_REPO_ROOT << "\n";
  } else if (load_world_map_sites(wm, "", atlas) && !atlas.empty()) {
    check(!atlas.empty(), "world_map buildings load");
    bool all_uv = true;
    for (const auto& s : atlas) {
      if (!s.has_world_uv) all_uv = false;
    }
    check(all_uv, "every world_map building has world_uv");
    place_buildings(atlas, 0.5, 0.5);
    check(all_coordinates_resolved(atlas), "every building UV resolves to a placement");
    check(find_overlaps(atlas).empty(), "kind-table footprints: no overlaps across regions");

    int matched = 0;
    for (auto& s : atlas) {
      const MeasuredModel* m = measured_for(s.id);
      if (!m) continue;  // a building added later keeps its kind footprint
      ++matched;
      FootprintEvidence ev;
      ev.has_stats_size = true;
      ev.stats_x_m = m->x_m;
      ev.stats_z_m = m->z_m;
      ev.stats_height_m = m->h_m;
      check(s.kind == m->kind, "world_map kind of " + s.id + " is " + m->kind);
      check(resolve_footprint(s, ev) == FootprintSource::Stats, s.id + " sized from the fixture");
    }
    check(matched == static_cast<int>(sizeof(kMeasured) / sizeof(kMeasured[0])),
          "every measured model id is in world_map.json");
    const auto hits = find_overlaps(atlas);
    check(hits.empty(), "measured footprints: no overlaps across all regions (" +
                            describe_overlaps(hits) + ")");
    double min_sep = 1e9;
    std::string min_pair;
    for (std::size_t i = 0; i < atlas.size(); ++i) {
      for (std::size_t j = i + 1; j < atlas.size(); ++j) {
        const double sep = aabb_separation(site_aabb(atlas[i]), site_aabb(atlas[j]));
        if (sep < min_sep) {
          min_sep = sep;
          min_pair = atlas[i].id + "/" + atlas[j].id;
        }
      }
    }
    std::cout << "world_map measured footprints: " << atlas.size() << " sites, closest pair "
              << min_pair << " gap " << min_sep << " m\n";

    // Enter at each building (origin on its world_uv), with every region present.
    for (const auto& anchor : atlas) {
      std::vector<BuildingSite> here = atlas;
      for (auto& s : here) {
        uv_to_east_south(s.world_u, s.world_v, anchor.world_u, anchor.world_v, kStreetMetersPerUv,
                         s.east_m, s.south_m);
      }
      const auto props = build_surroundings(here);
      std::string why;
      const bool clear = surroundings_clear(here, props, &why);
      check(clear, "entering at " + anchor.id + ": props clear (" + why + ")");
      const SceneFraming f = frame_scene(here, props, 55.0, 1.6);
      const BuildingSite* self = nullptr;
      for (const auto& s : here) {
        if (s.id == anchor.id) self = &s;
      }
      check(self && std::find(f.framed_ids.begin(), f.framed_ids.end(), anchor.id) !=
                        f.framed_ids.end(),
            "entering at " + anchor.id + " frames it");
      check(self && framing_shows_site(f, *self, 1280.0, 800.0),
            "entering at " + anchor.id + ": fits the view at real size");
      const Vec3 ws = walk_start_position(here, props);
      check(point_clear_of_sites(ws.x, ws.z, here),
            "entering at " + anchor.id + ": Walk starts outside every footprint");
    }
  } else {
    check(false, "load shipped world_map.json buildings");
  }

  // 13. Model resolution (scene_models): precedence, unreadable staged files, LOD checks.
  {
    namespace ab = rp::dashboard::atlas_buildings;
    namespace fs = std::filesystem;
    check(!Footprint{}.is_set() && footprint_for_kind("no_such_kind").is_set(),
          "a default Footprint is unset; the kind table always gives a size");

    // LOD bounds: a small offset lines up and grows the cover box about LOD0's centre; a
    // level exported 60 m off does not line up.
    const ModelBounds l0{-15.0, 0.0, -10.0, 15.0, 12.0, 10.0};
    const ModelBounds l1{-15.3, 0.0, -10.0, 15.0, 12.2, 10.1};
    const ModelBounds off{45.0, 0.0, -10.0, 75.0, 12.0, 10.0};
    check(lod_bounds_line_up(l0, l1) && !lod_bounds_line_up(l0, off),
          "LOD1 0.3 m wider lines up; LOD1 60 m off does not");
    const ModelBounds cover = lod_cover_bounds(l0, {l1});
    check(near(cover.min_x, -15.3) && near(cover.max_x, 15.3) && near(cover.max_z, 10.1) &&
              near(cover.min_z, -10.1) && near(cover.max_y, 12.2),
          "cover box: symmetric about LOD0's centre, holds every level");
    const ModelFit cf = fit_model(cover);
    check(near(cf.centre_x, 0.0) && near(cf.centre_z, 0.0) && cf.scale == 1.0,
          "cover box keeps LOD0's centre (no shift when the LOD switches), scale 1");

    // Folders on disk: staged override over the data dir.
    const fs::path tmp = fs::temp_directory_path() / "rp_scene_models_core_test";
    std::error_code ec;
    fs::remove_all(tmp, ec);
    const fs::path staged = tmp / "staged";
    const fs::path data = tmp / "data";
    const fs::path repo = tmp / "repo";
    fs::create_directories(staged / "reg" / "hall" , ec);
    fs::create_directories(staged / "reg" / "tower", ec);
    fs::create_directories(data / "atlas" / "models" / "reg", ec);
    fs::create_directories(repo, ec);
    std::string err;
    const bool wrote =
        ab::write_architectural_test_glb(data / "atlas" / "models" / "reg" / "hall.glb", 1, &err, 0) &&
        ab::write_architectural_test_glb(staged / "reg" / "hall" / "hall.glb", 4, &err, 0) &&
        ab::write_architectural_test_glb(staged / "reg" / "tower" / "tower.glb", 0, &err, 0) &&
        ab::write_architectural_test_glb(staged / "reg" / "tower" / "tower_lod1.glb", 0, &err, 1);
    check(wrote, "write test GLBs: " + err);
    const ModelRoots roots{data, repo, staged};
    ModelFileOnDisk first = first_model_file_on_disk("reg", "hall", roots);
    check(first.rank == 0 && first.file == staged / "reg" / "hall" / "hall.glb",
          "first file on disk: the staged nested hall");
    check(first_model_file_on_disk("reg", "hall", ModelRoots{data, repo, {}}).rank == 2,
          "without the override: the data-dir hall");

    BuildingSite hall = make_site("hall", "gallery", 0.0, 0.0, Footprint{});
    BuildingSite tower = make_site("tower", "spires", 0.0, 0.0, Footprint{});
    auto resolve = [&](const BuildingSite& s) {
      const auto cat = ab::discover_region_buildings("reg", "", "", "", data, repo, staged);
      return resolve_site_model(s, "reg", cat, roots, load_mesh_or_null);
    };
    SiteModelInfo good = resolve(hall);
    check(good.mesh_ok && !good.unreadable && good.provenance == ab::ProvenanceKind::StagedPreview,
          "readable staged hall wins and is drawn from its mesh");
    const ModelBounds staged_bounds = good.bounds;

    // The staged hall is still being written: its header length runs past the end of the file.
    const fs::path hall_glb = staged / "reg" / "hall" / "hall.glb";
    const auto full_size = fs::file_size(hall_glb, ec);
    fs::resize_file(hall_glb, full_size / 2, ec);
    {
      std::ofstream st(staged / "reg" / "hall" / "stats.json");
      st << R"({"building_id": "hall", "footprint_metres": [39.0, 28.0], "height_metres": 17.0})";
    }
    SiteModelInfo half = resolve(hall);
    check(half.unreadable && !half.mesh_ok && half.lods.count() == 0,
          "half-written staged hall: unreadable, boxed (not the older data-dir hall)");
    check(half.unreadable_file == hall_glb, "unreadable file is the staged hall");
    check(half.evidence.has_stats_size && near(half.evidence.stats_x_m, 39.0) &&
              near(half.evidence.stats_z_m, 28.0) && near(half.evidence.stats_height_m, 17.0),
          "half-written staged hall: sized from the stats.json beside it");
    BuildingSite hs = hall;
    check(resolve_footprint(hs, half.evidence) == FootprintSource::Stats && near(hs.footprint.east_m, 39.0),
          "half-written staged hall: footprint source stats");
    check(!half.warnings.empty(), "half-written staged hall is reported");
    fs::remove(staged / "reg" / "hall" / "stats.json", ec);
    SiteModelInfo half_nostats = resolve(hall);
    BuildingSite hk = hall;
    check(half_nostats.unreadable &&
              resolve_footprint(hk, half_nostats.evidence) == FootprintSource::Kind,
          "half-written staged hall without stats.json: kind table, still not the old model");
    (void)staged_bounds;

    // A truncated LOD1 is dropped from the set (LOD0 drawn instead of a box).
    SiteModelInfo t_ok = resolve(tower);
    check(t_ok.mesh_ok && t_ok.lods.has(1), "tower: LOD0 + LOD1 load");
    const fs::path lod1 = staged / "reg" / "tower" / "tower_lod1.glb";
    fs::resize_file(lod1, fs::file_size(lod1, ec) / 2, ec);
    SiteModelInfo t_cut = resolve(tower);
    check(t_cut.mesh_ok && !t_cut.lods.has(1) && t_cut.lods.has(0) && !t_cut.warnings.empty(),
          "tower: unreadable LOD1 is dropped and reported, LOD0 still drawn");
    check(scene_glb_lod(250.0, 6.0, 0, t_cut.lods) == 0, "far tower falls back to LOD0, not a box");
    fs::remove_all(tmp, ec);

    // Labels: a roof label behind a nearer building is hidden, an open line is not.
    std::vector<BuildingSite> row = {make_site("near", "hall", 0.0, 0.0, Footprint{20.0, 20.0, 15.0}),
                                     make_site("far", "hall", 0.0, -100.0, Footprint{20.0, 20.0, 10.0})};
    const Vec3 eye{0.0, 1.7, 40.0};
    check(point_hidden_by_sites(eye, {0.0, 10.6, -100.0}, row, 1),
          "far roof label behind the near building is hidden");
    check(!point_hidden_by_sites(eye, {0.0, 15.6, 0.0}, row, 0), "near roof label is shown");
    check(!point_hidden_by_sites({0.0, 80.0, 40.0}, {0.0, 10.6, -100.0}, row, 1),
          "far label seen over the near roof is shown");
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
    // Real-size buildings framed on entering (eye ~2.5-3.5 radii away) stay on LOD0.
    check(scene_glb_lod(85.0, 20.0, scene_floor, full) == 0, "20 m radius at 85 m -> LOD0");
    check(scene_glb_lod(95.0, 20.0, scene_floor, full) == 1, "20 m radius at 95 m -> LOD1");
  }

  // 14. Compass heading formatter (0 = North/-Z, 90 = East/+X, 180 = South/+Z, 270 = West/-X).
  {
    check(near(normalize_heading_deg(0.0), 0.0, 1e-9), "heading 0 normalizes to 0");
    check(near(normalize_heading_deg(-90.0), 270.0, 1e-9), "heading -90 normalizes to 270");
    check(near(normalize_heading_deg(405.0), 45.0, 1e-9), "heading 405 normalizes to 45");
    check(near(normalize_heading_deg(std::numeric_limits<double>::quiet_NaN()), 0.0, 1e-9),
          "non-finite heading falls back to 0");
    check(compass_cardinal(0.0) == "N" && compass_cardinal(45.0) == "NE" &&
              compass_cardinal(90.0) == "E" && compass_cardinal(135.0) == "SE" &&
              compass_cardinal(180.0) == "S" && compass_cardinal(225.0) == "SW" &&
              compass_cardinal(270.0) == "W" && compass_cardinal(315.0) == "NW",
          "8-point compass cardinals match yaw convention");
    check(format_compass_heading(0.0) == "N · 0°", "format N 0");
    check(format_compass_heading(45.0) == "NE · 45°", "format NE 45");
    check(format_compass_heading(90.0) == "E · 90°", "format E 90");
    check(format_compass_heading(-135.0) == "SW · 225°", "format negative yaw as SW 225");
    check(format_compass_heading(359.8) == "N · 0°", "359.8 wraps to N 0 (never 360)");
    check(format_compass_heading(720.0) == "N · 0°", "720 wraps to N 0");
  }

  // 15. Single-site focus framing and placed-site cycling helpers.
  {
    const BuildingSite tower = make_site("spires", "spires", 45.0, -30.0, Footprint{26.0, 28.0, 36.0});
    const SceneFraming sf = frame_site(tower, 55.0, 1280.0 / 800.0, 60.0, 20.0);
    check(near(sf.target_x, 45.0, 1e-9) && near(sf.target_z, -30.0, 1e-9) &&
              near(sf.target_y, 18.0, 1e-9),
          "frame_site centers on the building footprint and mid-height");
    check(near(sf.yaw_deg, 60.0, 1e-9) && near(sf.pitch_deg, 20.0, 1e-9),
          "frame_site preserves requested yaw/pitch");
    check(!sf.framed_pad && sf.framed_ids.size() == 1 && sf.framed_ids[0] == "spires",
          "frame_site records only the focused site id");
    check(framing_shows_site(sf, tower, 1280.0, 800.0) && sf.distance <= kFrameMaxDistanceM,
          "frame_site keeps the whole building in view");

    BuildingSite unplaced = make_site("ghost", "salon", 0.0, 0.0, Footprint{12.0, 12.0, 10.0});
    unplaced.placed = false;
    std::vector<BuildingSite> list{
        make_site("first", "salon", 0.0, 0.0, Footprint{12.0, 12.0, 10.0}),
        unplaced,
        make_site("second", "temple", 40.0, 0.0, Footprint{20.0, 20.0, 12.0}),
        make_site("third", "ruins", 80.0, 0.0, Footprint{24.0, 24.0, 10.0}),
    };
    check(next_placed_site_index({}, "", 1) == -1, "empty list cycles to -1");
    check(next_placed_site_index(list, "", 1) == 0, "empty selection +1 picks first placed site");
    check(next_placed_site_index(list, "", -1) == 3, "empty selection -1 picks last placed site");
    check(next_placed_site_index(list, "first", 1) == 2, "cycling skips unplaced site");
    check(next_placed_site_index(list, "second", 1) == 3, "second +1 -> third");
    check(next_placed_site_index(list, "third", 1) == 0, "third +1 wraps to first");
    check(next_placed_site_index(list, "first", -1) == 3, "first -1 wraps to third");
  }

  if (g_failures == 0) {
    std::cout << "atlas_scene_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_core_tests: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
