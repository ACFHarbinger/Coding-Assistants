#include "dashboard/screens/atlas/scene/scene_models.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>
#include <system_error>

namespace rp::dashboard::atlas_scene {

namespace ab = rp::dashboard::atlas_buildings;

namespace {

std::string fmt_m(double v) {
  std::ostringstream os;
  os.setf(std::ios::fixed);
  os.precision(1);
  os << v;
  return os.str();
}

ModelBounds bounds_of(const ab::MeshData& m) {
  return {m.bounds_min.x, m.bounds_min.y, m.bounds_min.z,
          m.bounds_max.x, m.bounds_max.y, m.bounds_max.z};
}

}  // namespace

ModelFileOnDisk first_model_file_on_disk(const std::string& region_id,
                                         const std::string& building_id,
                                         const ModelRoots& roots) {
  ModelFileOnDisk out;
  if (region_id.empty() || building_id.empty()) return out;
  const std::filesystem::path dirs[3] = {
      roots.override_root.empty() ? std::filesystem::path() : roots.override_root / region_id,
      roots.repo_root.empty()
          ? std::filesystem::path()
          : roots.repo_root / "game" / "art" / "models" / "atlas" / region_id,
      roots.data_root.empty() ? std::filesystem::path()
                              : roots.data_root / "atlas" / "models" / region_id,
  };
  std::error_code ec;
  for (int rank = 0; rank < 3; ++rank) {
    if (dirs[rank].empty()) continue;
    // Same order as discovery: flat files before the nested `<id>/<id>.glb` layout.
    for (const auto& cand : {dirs[rank] / (building_id + ".glb"), dirs[rank] / (building_id + ".gltf"),
                             dirs[rank] / building_id / (building_id + ".glb"),
                             dirs[rank] / building_id / (building_id + ".gltf")}) {
      if (std::filesystem::is_regular_file(cand, ec)) {
        out.file = cand;
        out.rank = rank;
        return out;
      }
    }
  }
  return out;
}

int provenance_rank(ab::ProvenanceKind provenance) {
  switch (provenance) {
    case ab::ProvenanceKind::StagedPreview:
      return 0;
    case ab::ProvenanceKind::RepoCleared:
      return 1;
    case ab::ProvenanceKind::NcInternalOnly:
      return 2;
    case ab::ProvenanceKind::Unknown:
      break;
  }
  return 3;
}

bool lod_bounds_line_up(const ModelBounds& lod0, const ModelBounds& coarse) {
  if (!lod0.valid() || !coarse.valid()) return false;
  const double tol_x = std::max(kLodAlignToleranceM, kLodAlignToleranceFrac * (lod0.max_x - lod0.min_x));
  const double tol_y = std::max(kLodAlignToleranceM, kLodAlignToleranceFrac * (lod0.max_y - lod0.min_y));
  const double tol_z = std::max(kLodAlignToleranceM, kLodAlignToleranceFrac * (lod0.max_z - lod0.min_z));
  return coarse.min_x >= lod0.min_x - tol_x && coarse.max_x <= lod0.max_x + tol_x &&
         coarse.min_y >= lod0.min_y - tol_y && coarse.max_y <= lod0.max_y + tol_y &&
         coarse.min_z >= lod0.min_z - tol_z && coarse.max_z <= lod0.max_z + tol_z;
}

ModelBounds lod_cover_bounds(const ModelBounds& lod0, const std::vector<ModelBounds>& extra) {
  ModelBounds u = lod0;
  for (const auto& b : extra) u = merge_bounds(u, b);
  const double cx = 0.5 * (lod0.min_x + lod0.max_x);
  const double cz = 0.5 * (lod0.min_z + lod0.max_z);
  const double hx = std::max(cx - u.min_x, u.max_x - cx);
  const double hz = std::max(cz - u.min_z, u.max_z - cz);
  return {cx - hx, u.min_y, cz - hz, cx + hx, u.max_y, cz + hz};
}

std::shared_ptr<const ab::MeshData> load_mesh_or_null(const std::filesystem::path& p) {
  if (p.empty()) return nullptr;
  auto mesh = std::make_shared<ab::MeshData>();
  std::string err;
  if (ab::load_glb_mesh(p, *mesh, &err) && !mesh->empty()) return mesh;
  return nullptr;
}

SiteModelInfo resolve_site_model(const BuildingSite& site, const std::string& region_id,
                                 const ab::RegionBuildingsCatalog& catalog,
                                 const ModelRoots& roots, const MeshLoader& load) {
  SiteModelInfo sm;
  if (region_id.empty() || site.id.empty()) return sm;
  const ModelFileOnDisk on_disk = first_model_file_on_disk(region_id, site.id, roots);
  const int idx = ab::find_building_index(catalog, site.id);
  const ab::BuildingEntry* entry =
      idx >= 0 ? &catalog.buildings[static_cast<std::size_t>(idx)] : nullptr;
  const bool entry_ok = entry && entry->has_model;
  if (!entry_ok && on_disk.rank < 0) return sm;  // no model anywhere: kind table

  std::filesystem::path stats_for;  // GLB whose stats.json sizes the box, if needed
  if (on_disk.rank >= 0 && (!entry_ok || provenance_rank(entry->provenance) > on_disk.rank)) {
    // Discovery dropped the file that should win (bad header, or still being written). Do
    // not draw an older model from a lower-precedence folder instead: box it, sized from the
    // stats.json beside the file that should win.
    sm.unreadable = true;
    sm.unreadable_file = on_disk.file;
    sm.display_path = on_disk.file.string();
    stats_for = on_disk.file;
    sm.warnings.push_back(site.id + ": " + on_disk.file.string() +
                          " is on disk but cannot be read (bad or partly written GLB); "
                          "drawing its box");
  } else {
    sm.provenance = entry->provenance;
    sm.display_path = entry->display_path;
    stats_for = entry->file_path;
    const ab::LodSet files = ab::find_lod_files(entry->file_path);
    const auto lod0 = load ? load(files.levels[0]) : nullptr;
    ModelBounds b0;
    if (lod0) b0 = bounds_of(*lod0);
    if (!lod0 || !b0.valid()) {
      sm.unreadable = true;
      sm.unreadable_file = entry->file_path;
      sm.warnings.push_back(site.id + ": LOD0 " + entry->file_path.string() +
                            " has no readable mesh; drawing its box");
    } else if (!b0.plausible()) {
      sm.rejected = true;
      sm.warnings.push_back(site.id + ": model bounds " + fmt_m(b0.max_x - b0.min_x) + " x " +
                            fmt_m(b0.max_y - b0.min_y) + " x " + fmt_m(b0.max_z - b0.min_z) +
                            " m exceed " + fmt_m(kMaxModelExtentM) + " m; drawing its box");
    } else {
      sm.lods.levels[0] = files.levels[0];
      std::vector<ModelBounds> extra;
      for (int level = 1; level < 3; ++level) {
        if (!files.has(level)) continue;
        const auto m = load(files.levels[level]);
        if (!m) {
          sm.warnings.push_back(site.id + ": LOD" + std::to_string(level) + " " +
                                files.levels[level].string() +
                                " cannot be read; that level is not drawn");
          continue;
        }
        const ModelBounds lb = bounds_of(*m);
        if (!lod_bounds_line_up(b0, lb)) {
          sm.warnings.push_back(site.id + ": LOD" + std::to_string(level) + " bounds x [" +
                                fmt_m(lb.min_x) + ", " + fmt_m(lb.max_x) + "] z [" +
                                fmt_m(lb.min_z) + ", " + fmt_m(lb.max_z) +
                                "] do not line up with LOD0 x [" + fmt_m(b0.min_x) + ", " +
                                fmt_m(b0.max_x) + "] z [" + fmt_m(b0.min_z) + ", " +
                                fmt_m(b0.max_z) + "]; that level is not drawn");
          continue;
        }
        sm.lods.levels[level] = files.levels[level];
        extra.push_back(lb);
      }
      sm.bounds = lod_cover_bounds(b0, extra);
      sm.fit = fit_model(sm.bounds);
      sm.mesh_ok = true;
      sm.evidence.has_mesh_bounds = true;
      sm.evidence.mesh_bounds = sm.bounds;
    }
  }
  if (!sm.mesh_ok && !stats_for.empty()) {
    ab::ModelStats stats;
    if (ab::load_model_stats(stats_for, stats) && ab::stats_file_is_per_model(stats_for, stats) &&
        stats.has_footprint()) {
      sm.evidence.has_stats_size = true;
      sm.evidence.stats_x_m = stats.footprint_x_m;
      sm.evidence.stats_z_m = stats.footprint_z_m;
      sm.evidence.stats_height_m = stats.height_m;
    }
  }
  return sm;
}

}  // namespace rp::dashboard::atlas_scene
