#pragma once

// Qt-free: which model file a placed street-scene site draws, and the footprint evidence it
// gives (lane: claude-atlas-scene). The viewport and the live-model ctest share this, so the
// test checks the footprints the scene actually uses.
//
// Order for one site:
//   1. The first `<id>.glb` / `<id>.gltf` / `<id>/<id>.glb` on disk, in discovery precedence
//      (RP_ATLAS_MODELS_DIR, then game/art/models/atlas, then the data dir). When discovery
//      skipped that file (bad header, or still being written: header length past the end of
//      the file) or its LOD0 mesh does not load, the site is `unreadable`: it draws a box
//      sized from that file's per-model stats.json (else the kind table). It never silently
//      falls back to an older model further down the precedence list.
//   2. LOD0 mesh bounds, grown symmetrically about LOD0's centre to cover LOD1/LOD2 (so the
//      footprint holds at every level and no level shifts when the LOD switches). A coarser
//      level that does not load, or whose bounds stick out of LOD0's by more than
//      kLodAlignToleranceM / kLodAlignToleranceFrac, is dropped from the LOD set (LOD0 or the
//      other level is drawn instead) and reported.

#include <filesystem>
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "dashboard/screens/atlas/buildings/atlas_building_mesh.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"
#include "dashboard/screens/atlas/scene/scene_placement.hpp"

namespace rp::dashboard::atlas_scene {

inline constexpr double kLodAlignToleranceM = 1.5;
inline constexpr double kLodAlignToleranceFrac = 0.10;

struct ModelRoots {
  std::filesystem::path data_root;      // $ROGUE_PLAY_DATA (atlas/models/<region>/)
  std::filesystem::path repo_root;      // repo checkout (game/art/models/atlas/<region>/)
  std::filesystem::path override_root;  // RP_ATLAS_MODELS_DIR (<region>/)
};

// The first model file for `building_id` on disk in discovery precedence, whether or not it
// can be read. rank: 0 override, 1 repo, 2 data dir; -1 and an empty path when none.
struct ModelFileOnDisk {
  std::filesystem::path file;
  int rank = -1;
};
ModelFileOnDisk first_model_file_on_disk(const std::string& region_id,
                                         const std::string& building_id,
                                         const ModelRoots& roots);

// Precedence rank of a discovered entry's provenance (same scale as ModelFileOnDisk::rank).
int provenance_rank(atlas_buildings::ProvenanceKind provenance);

// True when coarse bounds stay within the tolerance of LOD0's on every side.
bool lod_bounds_line_up(const ModelBounds& lod0, const ModelBounds& coarse);

// Box centred on LOD0's centre (x/z) that holds LOD0 and every `extra` box: the footprint
// covers each level, and every level is drawn about the same centre.
ModelBounds lod_cover_bounds(const ModelBounds& lod0, const std::vector<ModelBounds>& extra);

// Everything the scene knows about one site's model.
struct SiteModelInfo {
  atlas_buildings::LodSet lods;  // only levels that loaded and line up; empty: draw the box
  atlas_buildings::ProvenanceKind provenance = atlas_buildings::ProvenanceKind::Unknown;
  std::string display_path;
  // lod_cover_bounds of the loaded levels (model space); the site footprint is this box.
  ModelBounds bounds;
  // Fit of those bounds onto the site: centre (x/z), ground (y), radius, height. Every
  // LOD is drawn through model_placement(site, fit), at scale 1 (real metres).
  ModelFit fit;
  bool mesh_ok = false;     // LOD0 loaded, has triangles and plausible bounds
  bool rejected = false;    // LOD0 read but implausibly large (> kMaxModelExtentM): box
  bool unreadable = false;  // the file that should win could not be read: box
  std::filesystem::path unreadable_file;
  FootprintEvidence evidence;         // feed to resolve_footprint
  std::vector<std::string> warnings;  // one line each, for qWarning / test output
};

using MeshLoader =
    std::function<std::shared_ptr<const atlas_buildings::MeshData>(const std::filesystem::path&)>;

// Loads a mesh with load_glb_mesh (nullptr when unreadable or empty).
std::shared_ptr<const atlas_buildings::MeshData> load_mesh_or_null(const std::filesystem::path& p);

// Resolves the model for `site` in `region_id` against an already discovered `catalog`
// (discover_region_buildings with the same roots). `load` reads meshes (cache it in the UI).
SiteModelInfo resolve_site_model(const BuildingSite& site, const std::string& region_id,
                                 const atlas_buildings::RegionBuildingsCatalog& catalog,
                                 const ModelRoots& roots, const MeshLoader& load);

}  // namespace rp::dashboard::atlas_scene
