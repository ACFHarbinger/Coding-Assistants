#pragma once

// Qt-free GLB mesh reader, LOD-by-distance choice, and `stats.json` reader for Atlas
// buildings (street scene + building viewer).
//
// The reader is deliberately small: binary glTF 2.0 only, triangle primitives, float32
// POSITION, u8/u16/u32 (or no) indices, node TRS / matrix hierarchy, and per-material
// baseColorFactor + emissiveFactor (+ KHR_materials_emissive_strength). Textures, skins,
// morph targets, sparse accessors and Draco are ignored. Every offset is bounds-checked;
// a malformed file returns false with an error, never reads out of range.

#include <cstdint>
#include <filesystem>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

namespace rp::dashboard::atlas_buildings {

struct MeshMaterial {
  std::string name;
  float base[4] = {0.62f, 0.60f, 0.58f, 1.0f};  // linear baseColorFactor
  float emissive[3] = {0.0f, 0.0f, 0.0f};       // emissiveFactor * emissive_strength
  bool double_sided = false;
};

// Flat triangle soup in model space (node transforms already applied, glTF Y-up metres).
struct MeshData {
  std::vector<float> positions;              // 9 floats per triangle
  std::vector<std::uint16_t> tri_material;   // one material index per triangle
  std::vector<MeshMaterial> materials;       // last entry is the default material
  Vec3 bounds_min{0.0, 0.0, 0.0};
  Vec3 bounds_max{0.0, 0.0, 0.0};
  bool truncated = false;                    // hit max_triangles while reading

  int triangle_count() const { return static_cast<int>(tri_material.size()); }
  bool empty() const { return tri_material.empty(); }
};

// Reads a local `.glb` into `out`. `max_triangles` caps memory for hostile files.
bool load_glb_mesh(const std::filesystem::path& path, MeshData& out, std::string* error_out = nullptr,
                   int max_triangles = 200000);

// Same, from bytes already in memory (used by tests).
bool parse_glb_mesh(const std::vector<std::uint8_t>& bytes, MeshData& out,
                    std::string* error_out = nullptr, int max_triangles = 200000);

// ---------------------------------------------------------------------------
// LOD files: `<id>.glb` (LOD0) with optional sibling `<id>_lod1.glb`, `<id>_lod2.glb`.
// ---------------------------------------------------------------------------
struct LodSet {
  std::filesystem::path levels[3];  // empty path = level not present

  bool has(int level) const {
    return level >= 0 && level < 3 && !levels[level].empty();
  }
  int count() const { return (has(0) ? 1 : 0) + (has(1) ? 1 : 0) + (has(2) ? 1 : 0); }
  // "LOD0 · LOD1 · LOD2" style summary of the levels on disk ("none" when empty).
  std::string summary() const;
};

// Finds `<stem>_lod1.glb` / `<stem>_lod2.glb` beside `lod0_path`. `lod0_path` itself
// is level 0 when it is a regular file.
LodSet find_lod_files(const std::filesystem::path& lod0_path);

// Camera-distance thresholds. Each threshold grows with the building's bounding radius so a
// large citadel keeps detail further out than a small shrine gate.
struct LodDistances {
  double lod1_m = 40.0;          // beyond this, prefer LOD1
  double lod2_m = 100.0;         // beyond this, prefer LOD2
  double lod1_radius_mul = 3.0;  // lod1 threshold = max(lod1_m, radius * mul)
  double lod2_radius_mul = 8.0;  // lod2 threshold = max(lod2_m, radius * mul)
};

// The level the distance asks for (0, 1 or 2), ignoring which files exist.
int desired_lod_for_distance(double distance_m, double radius_m, const LodDistances& d = {});

// The level to draw for an already-decided `desired` level: that level if present, else the
// nearest finer level, else the nearest coarser one. -1 when the set is empty.
int choose_available_lod(int desired, const LodSet& set);

// The level to draw: the desired level if present, else the nearest finer level, else the
// nearest coarser one. -1 when the set is empty (caller draws its box fallback).
int choose_lod(double distance_m, double radius_m, const LodSet& set, const LodDistances& d = {});

// ---------------------------------------------------------------------------
// stats.json beside a GLB.
// ---------------------------------------------------------------------------
struct ModelStats {
  std::filesystem::path path;                                // the file that was read
  std::vector<std::pair<std::string, std::string>> fields;   // display key -> display value
  int triangles = -1;                                        // "triangles" if present
  double footprint_x_m = -1.0;                               // "footprint_metres"[0] (model X)
  double footprint_z_m = -1.0;                               // "footprint_metres"[1] (model Z)
  double height_m = -1.0;                                    // "height_metres"
  std::string building_id;                                   // "building_id" if present
  std::string region_id;                                     // "region_id" if present

  bool present() const { return !path.empty(); }
  bool has_footprint() const { return footprint_x_m > 0.0 && footprint_z_m > 0.0; }
};

// Candidate names, first match wins: `<stem>.stats.json`, `<stem>_stats.json`,
// `stats.json`, `scene_stats.json`. Returns empty when none exist.
std::filesystem::path find_stats_json(const std::filesystem::path& glb_path);

// True when `stats_path` can only describe `glb_path`: a `<stem>.stats.json` /
// `<stem>_stats.json` beside it, or a generic `stats.json` / `scene_stats.json` in the
// nested `<id>/<id>.glb` folder. A generic name in a flat region folder is shared by every
// model there, so its sizes must not be used as one building's footprint.
bool stats_file_is_per_model(const std::filesystem::path& glb_path,
                             const std::filesystem::path& stats_path);

// The path test above, plus what the file says about itself: a `building_id` must equal
// the GLB stem, and a generic-named file with no `building_id` but a `region_id` equal to
// the stem is a region-wide file beside a flat model named after its region (e.g.
// `sovereign_sanctum/sovereign_sanctum.glb` next to `sovereign_sanctum/stats.json`).
bool stats_file_is_per_model(const std::filesystem::path& glb_path, const ModelStats& stats);

// Flattens a JSON object into display rows (one nesting level, `parent.child` keys).
// Numbers print without trailing zeros, bools as yes/no, number arrays as `20 × 20`.
bool parse_model_stats_json(std::string_view json, ModelStats& out, std::string* error_out = nullptr);

// find_stats_json + parse. False (and `out` untouched except path) when absent or invalid.
bool load_model_stats(const std::filesystem::path& glb_path, ModelStats& out,
                      std::string* error_out = nullptr);

// ---------------------------------------------------------------------------
// Everything the building viewer's info panel shows about one model file.
// ---------------------------------------------------------------------------
struct BuildingModelInfo {
  bool ok = false;
  std::string error;
  int triangles = 0;                 // LOD0, counted from the mesh actually read
  std::uint64_t file_size_bytes = 0;
  LodSet lods;
  int lod_triangles[3] = {-1, -1, -1};  // per level from the GLB header (-1 = absent)
  bool has_bounds = false;
  Vec3 size_m{0.0, 0.0, 0.0};       // bounds extent: x = width, y = height, z = depth
  Vec3 bounds_min{0.0, 0.0, 0.0};   // model-space bounds (glTF root space)
  Vec3 bounds_max{0.0, 0.0, 0.0};
  int material_count = 0;
  ModelStats stats;                 // stats.present() when a stats file was found
  std::string stats_error;          // set when a stats file exists but failed to parse
};

BuildingModelInfo describe_model_file(const std::filesystem::path& glb_path);

}  // namespace rp::dashboard::atlas_buildings
