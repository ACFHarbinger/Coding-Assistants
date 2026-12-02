#pragma once

// Qt-free street-scene placement for Atlas buildings (lane 30).
//
// Atlas `world_map.json` `world_uv` is the source of truth. Scene coordinates:
//   X = East, Y = Up, Z = South (same as SceneCamera).
// Origin is the entered map (u, v). Scale is `kStreetMetersPerUv` so typical
// intra-region deltas (~0.01) become tens of metres — Kimi Cross's gothic
// street-corner trial is a 20 × 20 m footprint.
//
// Surroundings (ground tiles, paths, a lamp, crates) follow that trial's
// construction language. No crowds or characters.

#include <filesystem>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "scene_nav_model.hpp"

namespace rp::dashboard::atlas_scene {

// 1.0 UV spans the continent. 8000 m/UV keeps drafted intra-region spots
// (harbour town vs hydrangea temple ≈ 0.006 UV) from overlapping 20 m footprints.
inline constexpr double kStreetMetersPerUv = 8000.0;
inline constexpr double kOverlapPaddingM = 0.50;
inline constexpr double kStreetFootprintM = 20.0;

// Triangle budgets for nc_internal_only GLBs under $ROGUE_PLAY_DATA/atlas/models/.
inline constexpr int kLod0MaxTriangles = 25000;  // Scene (Kimi trial was 22 434)
inline constexpr int kLod1MaxTriangles = 8000;   // Street
inline constexpr int kLod2MaxTriangles = 1500;   // District silhouette

enum class BuildingLodTier {
  Full = 0,       // Scene: roofs, doors, windows
  Street = 1,     // Street: box + roof
  District = 2,   // District: box only
};

struct Footprint {
  double east_m = 14.0;
  double south_m = 12.0;
  double height_m = 8.0;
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
  bool placed = false;
  std::string skip_reason;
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

Footprint footprint_for_kind(std::string_view kind);

BuildingLodTier building_lod_for_level(AtlasZoomLevel level);

// East/South metres from UV delta. v increases South (+Z).
void uv_to_east_south(double world_u, double world_v, double origin_u, double origin_v,
                      double meters_per_uv, double& east_m, double& south_m);

Aabb2 site_aabb(const BuildingSite& site);

bool aabb_overlap(const Aabb2& a, const Aabb2& b, double padding_m = kOverlapPaddingM);

double aabb_overlap_depth(const Aabb2& a, const Aabb2& b);

// Places every site that has world_uv. Missing UV is recorded, not invented.
void place_buildings(std::vector<BuildingSite>& sites, double origin_u, double origin_v,
                     double meters_per_uv = kStreetMetersPerUv);

std::vector<OverlapHit> find_overlaps(const std::vector<BuildingSite>& sites,
                                      double padding_m = kOverlapPaddingM);

bool all_coordinates_resolved(const std::vector<BuildingSite>& sites);

// Ground tiles, curb, lamp, crates, drain, and a path toward each nearby building.
// Seed 27011 matches Kimi's street-corner trial.
std::vector<SurroundingPiece> build_surroundings(const std::vector<BuildingSite>& sites,
                                                 unsigned seed = 27011);

// Parses continent.regions[].buildings[] from world_map.json (JSON only).
// Empty region_id loads every region. Returns false if the file is missing/invalid.
bool load_world_map_sites(const std::filesystem::path& world_map_json, std::string_view region_id,
                          std::vector<BuildingSite>& out);

std::string surrounding_kind_id(SurroundingKind kind);

// GLB level for one placed building: camera distance picks LOD0/1/2 (radius-scaled
// thresholds), the zoom tier is a floor (Street never draws LOD0), and the result falls
// back to whatever files exist. -1 = no GLB (draw the box).
int scene_glb_lod(double distance_m, double radius_m, int tier_floor,
                  const rp::dashboard::atlas_buildings::LodSet& lods);

}  // namespace rp::dashboard::atlas_scene
