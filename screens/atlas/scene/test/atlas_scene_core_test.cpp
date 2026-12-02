// Qt-free core unit tests for Maps-style continuous zoom (Lane 21) and street-scene
// placement: model footprints, overlaps, surroundings and framing (lane 30).
#include <algorithm>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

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

// LOD0 sizes of the current model generation (metres: east × south × height), measured from
// the staged GLBs (stats.json footprint_metres / height_metres, 2026-12-02). A fixture, so the
// test does not read the gitignored temp/ tree.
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
    check(fit_model(mesh_ev.mesh_bounds).scale == 1.0, "model larger than its kind stays at scale 1");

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
  }

  // 12. The shipped world_map with the measured model footprints: no overlaps anywhere, with
  // every region loaded together; entering at each building keeps props clear and frames it.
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
    check(find_overlaps(atlas).empty(), "kind-table footprints: no overlaps across regions");

    int matched = 0;
    bool kinds_close = true;
    for (auto& s : atlas) {
      const MeasuredModel* m = measured_for(s.id);
      if (!m) continue;  // a building added later keeps its kind footprint
      ++matched;
      FootprintEvidence ev;
      ev.has_stats_size = true;
      ev.stats_x_m = m->x_m;
      ev.stats_z_m = m->z_m;
      ev.stats_height_m = m->h_m;
      resolve_footprint(s, ev);
      const Footprint k = footprint_for_kind(s.kind);
      if (s.kind != m->kind || std::fabs(k.east_m - m->x_m) > 1.0 ||
          std::fabs(k.south_m - m->z_m) > 1.0 || std::fabs(k.height_m - m->h_m) > 1.0) {
        kinds_close = false;
        std::cerr << "kind table off for " << s.id << " (" << s.kind << ")\n";
      }
    }
    check(matched == static_cast<int>(sizeof(kMeasured) / sizeof(kMeasured[0])),
          "every measured model id is in world_map.json");
    check(kinds_close, "kind table within 1 m of the measured model of that kind");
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
    }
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
    // Real-size buildings framed on entering (eye ~2.5-3.5 radii away) stay on LOD0.
    check(scene_glb_lod(85.0, 20.0, scene_floor, full) == 0, "20 m radius at 85 m -> LOD0");
    check(scene_glb_lod(95.0, 20.0, scene_floor, full) == 1, "20 m radius at 95 m -> LOD1");
  }

  if (g_failures == 0) {
    std::cout << "atlas_scene_core_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_core_tests: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
