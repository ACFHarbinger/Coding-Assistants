#pragma once

// Qt-free street-scene placement for Atlas buildings (lane 30).
//
// Atlas `world_map.json` `world_uv` is the source of truth. Scene coordinates:
//   X = East, Y = Up, Z = South (same as SceneCamera).
// Origin is the entered map (u, v). Scale is `kStreetMetersPerUv` so typical
// intra-region deltas (~0.01) become tens of metres.
//
// Footprints. Each placed building's footprint (east × south × height, metres) comes
// from, best first:
//   1. the LOD0 mesh bounds of its GLB (exact; the mesh is drawn 1:1, never scaled),
//   2. `footprint_metres` / `height_metres` from a per-model stats.json when the GLB
//      cannot be read,
//   3. the per-kind table `footprint_for_kind` (box fallback, no model).
// A site's yaw turns the footprint (rotated AABB). Overlaps are reported, never hidden.
//
// Surroundings: a 20 × 20 m street-corner pad with pavement, curb, lamp, crates and a
// drain (the gothic street-corner trial's layout), plus paths toward nearby buildings.
// The corner is nudged off any building footprint and paths stop short of the walls.
// No crowds or characters.

#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "scene_nav_model.hpp"

namespace rp::dashboard::atlas_scene {

// 1.0 UV spans the continent. At 8000 m/UV the closest drafted pair (academy halls vs
// velvet salon, 0.012 × 0.010 UV) is 96 × 80 m apart, clear of their ~37 m and ~20 m
// model footprints.
inline constexpr double kStreetMetersPerUv = 8000.0;
// Clearance two building footprints must keep (metres); closer than this is an overlap.
inline constexpr double kOverlapPaddingM = 0.50;
// Side of the square street-corner ground pad (not a building footprint).
inline constexpr double kStreetCornerPadM = 20.0;
// Path width and how far a path may run from the corner pad to a building wall.
inline constexpr double kPathWidthM = 1.6;
inline constexpr double kPathReachM = 90.0;

// Triangle budgets for nc_internal_only GLBs under $ROGUE_PLAY_DATA/atlas/models/.
inline constexpr int kLod0MaxTriangles = 25000;  // Scene (Kimi trial was 22 434)
inline constexpr int kLod1MaxTriangles = 8000;   // Street
inline constexpr int kLod2MaxTriangles = 1500;   // District silhouette

enum class BuildingLodTier {
  Full = 0,       // Scene: roofs, doors, windows
  Street = 1,     // Street: box + roof
  District = 2,   // District: box only
};

// World-axis footprint of a placed building, centred on the site: east_m along X,
// south_m along Z (already turned by the site's yaw), height_m from the floor up.
struct Footprint {
  double east_m = 28.0;
  double south_m = 24.0;
  double height_m = 14.0;
};

// Where a site's footprint came from (best first: Mesh, Stats, Kind).
enum class FootprintSource {
  Kind = 0,   // footprint_for_kind table (no readable model)
  Stats = 1,  // stats.json footprint_metres / height_metres beside an unreadable GLB
  Mesh = 2,   // LOD0 mesh bounds (exact)
};

struct BuildingSite {
  std::string id;
  std::string title;
  std::string region_id;
  std::string kind;
  double world_u = 0.0;
  double world_v = 0.0;
  bool has_world_uv = false;
  double east_m = 0.0;    // placed X (East of origin)
  double south_m = 0.0;   // placed Z (South of origin)
  double yaw_deg = 0.0;   // 0 = front faces +Z (South)
  Footprint footprint;
  FootprintSource footprint_source = FootprintSource::Kind;
  bool placed = false;
  std::string skip_reason;
};

// Model-space bounds of a building mesh: glTF Y-up metres, before yaw +X = East and
// +Z = South. Need not be centred on the model origin.
struct ModelBounds {
  double min_x = 0.0;
  double min_y = 0.0;
  double min_z = 0.0;
  double max_x = 0.0;
  double max_y = 0.0;
  double max_z = 0.0;

  // Finite, positive X/Z extent and non-negative height.
  bool valid() const;
};

// How a model is put on its site: the bounds centre (x/z) goes to the site position, the
// bounds floor (min y) to the ground, and the mesh is drawn at `scale` = 1 (real metres).
struct ModelFit {
  double centre_x = 0.0;
  double centre_z = 0.0;
  double floor_y = 0.0;
  double scale = 1.0;
  double radius_m = 0.0;  // half the bounds diagonal
  double height_m = 0.0;
};

// What is known about a site's model, best first. Unset parts are ignored.
struct FootprintEvidence {
  bool has_mesh_bounds = false;
  ModelBounds mesh_bounds;        // LOD0 mesh bounds when the GLB was read
  bool has_stats_size = false;
  double stats_x_m = 0.0;         // stats.json footprint_metres[0] (model X)
  double stats_z_m = 0.0;         // stats.json footprint_metres[1] (model Z)
  double stats_height_m = 0.0;    // stats.json height_metres (<= 0: the kind's height)
};

struct Aabb2 {
  double min_x = 0.0;
  double min_z = 0.0;
  double max_x = 0.0;
  double max_z = 0.0;
};

struct OverlapHit {
  std::string id_a;
  std::string id_b;
  // How far the two footprints interpenetrate (> 0). A value <= 0 means they do not touch
  // but the gap (-overlap_m) is narrower than the clearance padding.
  double overlap_m = 0.0;
};

enum class SurroundingKind {
  Ground = 0,
  Pavement = 1,
  Curb = 2,
  Path = 3,
  Lamp = 4,
  Crate = 5,
  Drain = 6,
};

// A box on the ground: centre (x, z), base y, size w (local X) × h × d (local Z), turned
// by yaw_deg about Y with the same convention as BuildingSite (yaw 90 lays d along +X).
struct SurroundingPiece {
  SurroundingKind kind = SurroundingKind::Ground;
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
  double w = 1.0;
  double h = 0.1;
  double d = 1.0;
  double yaw_deg = 0.0;
};

// Typical footprint per world_map `kind` (rounded sizes of the current model generation).
// Only used when a site has no readable model and no per-model stats.json.
Footprint footprint_for_kind(std::string_view kind);

// "mesh" / "stats" / "kind".
std::string footprint_source_id(FootprintSource source);

// World-axis footprint of a `size_x` × `size_z` (model axes) rectangle centred on the site and
// turned by yaw_deg: quarter turns swap the axes exactly, other angles take the rotated AABB.
Footprint footprint_from_size(double size_x_m, double size_z_m, double height_m, double yaw_deg);

// footprint_from_size of the bounds extent; height is max_y - min_y (the floor sits on y = 0).
Footprint footprint_from_bounds(const ModelBounds& bounds, double yaw_deg);

// Centre/floor/radius of a model drawn 1:1 on its site.
ModelFit fit_model(const ModelBounds& bounds);

// Sets site.footprint and site.footprint_source from the best evidence: mesh bounds, then
// stats size, then footprint_for_kind(site.kind). Returns the source used.
FootprintSource resolve_footprint(BuildingSite& site, const FootprintEvidence& evidence);

struct FootprintSourceCounts {
  int mesh = 0;
  int stats = 0;
  int kind = 0;
};
// Counts placed sites by footprint source.
FootprintSourceCounts count_footprint_sources(const std::vector<BuildingSite>& sites);

// "footprints 3 mesh · 1 stats · 0 kind".
std::string describe_footprint_sources(const FootprintSourceCounts& counts);

BuildingLodTier building_lod_for_level(AtlasZoomLevel level);

// East/South metres from UV delta. v increases South (+Z).
void uv_to_east_south(double world_u, double world_v, double origin_u, double origin_v,
                      double meters_per_uv, double& east_m, double& south_m);

Aabb2 site_aabb(const BuildingSite& site);

// Ground-plane AABB of a (possibly turned) surrounding piece.
Aabb2 piece_aabb(const SurroundingPiece& piece);

// Signed distance between two boxes: > 0 is the gap along the axis that separates them,
// < 0 is how far they interpenetrate (the smaller of the two axis overlaps).
double aabb_separation(const Aabb2& a, const Aabb2& b);

// True when the boxes are closer than padding_m (or interpenetrate).
bool aabb_overlap(const Aabb2& a, const Aabb2& b, double padding_m = kOverlapPaddingM);

// Interpenetration depth (0 when the boxes do not intersect).
double aabb_overlap_depth(const Aabb2& a, const Aabb2& b);

// Places every site that has world_uv. Missing UV is recorded, not invented.
void place_buildings(std::vector<BuildingSite>& sites, double origin_u, double origin_v,
                     double meters_per_uv = kStreetMetersPerUv);

// Every pair of placed footprints closer than padding_m. Nothing is moved or scaled.
std::vector<OverlapHit> find_overlaps(const std::vector<BuildingSite>& sites,
                                      double padding_m = kOverlapPaddingM);

// "" when empty; else "1 overlap: a/b 3.2 m", "3 overlaps: a/b 3.2 m, c/d gap 0.3 m, +1 more".
std::string describe_overlaps(const std::vector<OverlapHit>& hits, std::size_t max_listed = 2);

bool all_coordinates_resolved(const std::vector<BuildingSite>& sites);

// Street-corner pad with pavement, curb, lamp, crates and drain, then up to six paths
// toward nearby buildings. Uses the sites' current footprints, so call it after the
// footprints are final. The corner sits at the origin unless that touches a footprint;
// then it moves to the nearest free spot (south first, toward the default camera). A path
// runs from the pad edge toward a building and stops kOverlapPaddingM short of its wall;
// a path that would cross another building is dropped.
// The first piece is always the pad when one could be placed.
std::vector<SurroundingPiece> build_surroundings(const std::vector<BuildingSite>& sites,
                                                 unsigned seed = 27011);

// Default Orbit framing on entering a location: the street-corner pad plus the buildings
// near the origin (footprint within kFrameNearM, else the nearest within kFrameReachM),
// at their real size. The camera backs off until the group's box fits the view with
// kFrameMarginFrac clear on every side, so a 40 m building neither fills nor overflows it.
inline constexpr double kFrameNearM = 25.0;
inline constexpr double kFrameReachM = 120.0;
inline constexpr double kFrameMinDistanceM = 18.0;
inline constexpr double kFrameMaxDistanceM = 100.0;  // the scene exits to the map at 110 m
inline constexpr double kFrameMarginFrac = 0.08;
struct SceneFraming {
  double target_x = 0.0;
  double target_y = 1.4;
  double target_z = 0.0;
  double distance = 38.0;
  double yaw_deg = 32.0;
  double pitch_deg = 26.0;
  std::vector<std::string> framed_ids;  // buildings the framing was built around
};
SceneFraming frame_scene(const std::vector<BuildingSite>& sites,
                         const std::vector<SurroundingPiece>& surroundings,
                         double fov_y_deg = 55.0, double aspect = 1.6);

// Parses continent.regions[].buildings[] from world_map.json (JSON only).
// Empty region_id loads every region. Returns false if the file is missing/invalid.
bool load_world_map_sites(const std::filesystem::path& world_map_json, std::string_view region_id,
                          std::vector<BuildingSite>& out);

std::string surrounding_kind_id(SurroundingKind kind);

// Street-scene LOD distances: LOD0 below max(40 m, 4.5 × radius), LOD1 below
// max(100 m, 8 × radius). The wider LOD0 range keeps the building framed on entering
// (eye ~2.5-3.5 radii away at real size) on its full mesh.
inline const rp::dashboard::atlas_buildings::LodDistances kSceneLodDistances{40.0, 100.0, 4.5, 8.0};

// GLB level for one placed building: camera distance picks LOD0/1/2 (radius-scaled
// thresholds, kSceneLodDistances), the zoom tier is a floor (Street never draws LOD0), and
// the result falls back to whatever files exist. -1 = no GLB (draw the box).
int scene_glb_lod(double distance_m, double radius_m, int tier_floor,
                  const rp::dashboard::atlas_buildings::LodSet& lods);

}  // namespace rp::dashboard::atlas_scene
