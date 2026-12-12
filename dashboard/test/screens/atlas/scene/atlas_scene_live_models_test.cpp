// Live-model check of the street-scene footprints (lane: claude-atlas-scene).
//
// Loads every building of the shipped world_map.json (all regions together) and resolves each
// site's model with resolve_site_model, the same code the viewport uses (LOD0 grown by
// LOD1/LOD2, stats.json for an unreadable file, kind table otherwise). It runs twice when the
// folders exist:
//   - "data dir": $ROGUE_PLAY_DATA (or ~/RoguePlay-Data) only, as the app runs by default;
//   - "staged": RP_ATLAS_MODELS_DIR (or the main checkout's temp/renders/models/atlas) over
//     the data dir, as the Overseer previews new models.
// Fails when any two footprints overlap (0.5 m padding), a model is not drawn 1:1, the props
// near a building run into a footprint, the default framing does not show the building whole,
// or the Walk eye starts inside a footprint. A model another agent enlarges or a new site
// therefore turns ctest red. Exits 77 (ctest: skipped) when neither model folder exists.
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <string>
#include <vector>

#include "screens/atlas/scene/scene_models.hpp"
#include "screens/atlas/scene/scene_nav_model.hpp"
#include "screens/atlas/scene/scene_placement.hpp"
#include "support/host_repo.hpp"

using namespace rp::dashboard::atlas_scene;
namespace ab = rp::dashboard::atlas_buildings;
namespace fs = std::filesystem;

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

bool dir_exists(const fs::path& p) {
  std::error_code ec;
  return !p.empty() && fs::is_directory(p, ec);
}

// The host Rogue Play checkout (game/data lives there): CMake finds it.
fs::path repo_root() { return fs::weakly_canonical(fs::path(RP_ATLAS_REPO_ROOT)); }

// A worktree's `.git` file names <main>/.git/worktrees/<name>; temp/ lives in <main>.
fs::path main_checkout(const fs::path& repo) {
  std::error_code ec;
  const fs::path git = repo / ".git";
  if (!fs::is_regular_file(git, ec)) return repo;
  std::ifstream in(git);
  std::string line;
  std::getline(in, line);
  const std::string tag = "gitdir:";
  if (line.rfind(tag, 0) != 0) return repo;
  std::string dir = line.substr(tag.size());
  while (!dir.empty() && (dir.front() == ' ' || dir.front() == '\t')) dir.erase(dir.begin());
  fs::path p(dir);
  // <main>/.git/worktrees/<name>
  if (p.parent_path().filename() == "worktrees" && p.parent_path().parent_path().filename() == ".git") {
    return p.parent_path().parent_path().parent_path();
  }
  return repo;
}

bool inside_open(double x, double z, const Aabb2& b) {
  return x > b.min_x + 1e-9 && x < b.max_x - 1e-9 && z > b.min_z + 1e-9 && z < b.max_z - 1e-9;
}

bool surroundings_clear(const std::vector<BuildingSite>& sites,
                        const std::vector<SurroundingPiece>& props, std::string* why) {
  for (const auto& p : props) {
    for (const auto& s : sites) {
      if (!s.placed) continue;
      const Aabb2 fb = site_aabb(s);
      if (p.kind != SurroundingKind::Path) {
        if (aabb_separation(piece_aabb(p), fb) < kOverlapPaddingM - 1e-9) {
          *why = surrounding_kind_id(p.kind) + " inside " + s.id;
          return false;
        }
        continue;
      }
      const Aabb2 grown{fb.min_x - kOverlapPaddingM, fb.min_z - kOverlapPaddingM,
                        fb.max_x + kOverlapPaddingM, fb.max_z + kOverlapPaddingM};
      const double yr = p.yaw_deg * 3.141592653589793 / 180.0;
      for (double u : {-p.w * 0.5, 0.0, p.w * 0.5}) {
        for (double t = -p.d * 0.5; t <= p.d * 0.5 + 1e-9; t += 0.1) {
          const double x = p.x + std::cos(yr) * u + std::sin(yr) * t;
          const double z = p.z - std::sin(yr) * u + std::cos(yr) * t;
          if (inside_open(x, z, grown)) {
            *why = "path runs into " + s.id;
            return false;
          }
        }
      }
    }
  }
  return true;
}

bool framing_shows_site(const SceneFraming& f, const BuildingSite& s, double w, double h) {
  SceneCamera cam;
  cam.reset();
  cam.target = {f.target_x, f.target_y, f.target_z};
  cam.distance = f.distance;
  cam.yaw_deg = f.yaw_deg;
  cam.pitch_deg = f.pitch_deg;
  const Aabb2 b = site_aabb(s);
  for (double x : {b.min_x, b.max_x}) {
    for (double y : {0.0, s.footprint.height_m}) {
      for (double z : {b.min_z, b.max_z}) {
        const ProjectedPoint p = cam.project({x, y, z}, w, h);
        if (!p.visible || p.x < 0.0 || p.x > w || p.y < 0.0 || p.y > h) return false;
      }
    }
  }
  return true;
}

void run_config(const std::string& name, const std::vector<BuildingSite>& loaded,
                const ModelRoots& roots) {
  std::cout << "== " << name << ": override=" << roots.override_root.string()
            << " data=" << roots.data_root.string() << "\n";
  std::vector<BuildingSite> atlas = loaded;
  std::map<std::string, ab::RegionBuildingsCatalog> catalogs;
  int counts[3] = {0, 0, 0};
  int unreadable = 0;
  for (auto& s : atlas) {
    const std::string region = ab::sanitize_slug(s.region_id);
    auto it = catalogs.find(region);
    if (it == catalogs.end()) {
      it = catalogs
               .emplace(region, ab::discover_region_buildings(region, "", "", "", roots.data_root,
                                                              roots.repo_root, roots.override_root))
               .first;
    }
    const SiteModelInfo sm = resolve_site_model(s, region, it->second, roots, load_mesh_or_null);
    for (const auto& w : sm.warnings) std::cout << "  WARN " << w << "\n";
    if (sm.unreadable) ++unreadable;
    const FootprintSource src = resolve_footprint(s, sm.evidence);
    ++counts[static_cast<int>(src)];
    if (sm.mesh_ok) {
      check(sm.fit.scale == 1.0, name + ": " + s.id + " drawn 1:1");
      const Footprint want = footprint_from_bounds(sm.bounds, s.yaw_deg);
      check(src == FootprintSource::Mesh && std::fabs(want.east_m - s.footprint.east_m) < 1e-9 &&
                std::fabs(want.south_m - s.footprint.south_m) < 1e-9,
            name + ": " + s.id + " footprint is its mesh bounds");
    }
    const Footprint k = footprint_for_kind(s.kind);
    std::cout << "  " << std::left << std::setw(20) << (region + "/") << std::setw(22) << s.id
              << std::right << std::fixed << std::setprecision(2) << std::setw(7)
              << s.footprint.east_m << " x " << std::setw(6) << s.footprint.south_m << " x "
              << std::setw(6) << s.footprint.height_m << "  " << footprint_source_id(src)
              << (sm.mesh_ok ? "  " + sm.display_path : std::string())
              << "  (kind table " << k.east_m << " x " << k.south_m << ")\n";
  }
  std::cout << "  footprints " << counts[2] << " mesh, " << counts[1] << " stats, " << counts[0]
            << " kind, " << unreadable << " unreadable\n";

  place_buildings(atlas, 0.5, 0.5);
  const auto hits = find_overlaps(atlas);
  check(hits.empty(), name + ": no footprint overlaps across all regions (" +
                          describe_overlaps(hits, hits.size()) + ")");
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
  std::cout << "  closest pair " << min_pair << " gap " << min_sep << " m\n";

  for (const auto& anchor : atlas) {
    std::vector<BuildingSite> here = atlas;
    for (auto& s : here) {
      uv_to_east_south(s.world_u, s.world_v, anchor.world_u, anchor.world_v, kStreetMetersPerUv,
                       s.east_m, s.south_m);
    }
    const auto props = build_surroundings(here);
    std::string why;
    check(surroundings_clear(here, props, &why), name + ": at " + anchor.id + " props clear (" + why + ")");
    const SceneFraming f = frame_scene(here, props, 55.0, 1.6);
    const BuildingSite* self = nullptr;
    for (const auto& s : here) {
      if (s.id == anchor.id) self = &s;
    }
    check(self && framing_shows_site(f, *self, 1280.0, 800.0),
          name + ": at " + anchor.id + " the default framing shows it whole");
    const Vec3 ws = walk_start_position(here, props);
    check(point_clear_of_sites(ws.x, ws.z, here), name + ": at " + anchor.id + " Walk starts clear");
  }
}

}  // namespace

int main() {
  const fs::path repo = repo_root();
  if (!rp::dashboard::test::host_has_world_map(repo)) return rp::dashboard::test::skip_without_host_data(repo);
  const fs::path wm = repo / "game" / "data" / "world_map" / "world_map.json";
  std::vector<BuildingSite> sites;
  if (!load_world_map_sites(wm, "", sites) || sites.empty()) {
    std::cerr << "FAIL: load " << wm << "\n";
    return 1;
  }

  fs::path override_root;
  if (const char* env = std::getenv(ab::kModelsOverrideEnv); env && *env) {
    override_root = env;
  } else {
    override_root = main_checkout(repo) / "temp" / "renders" / "models" / "atlas";
  }
  const fs::path data_root = ab::resolve_default_data_root();
  const bool have_data = dir_exists(data_root / "atlas" / "models");
  const bool have_override = dir_exists(override_root);
  if (!have_data && !have_override) {
    std::cout << "atlas_scene_live_models_tests: no model folders (" << data_root.string()
              << "/atlas/models, " << override_root.string() << "); skipped\n";
    return 77;
  }
  if (have_data) run_config("data dir", sites, ModelRoots{data_root, repo, {}});
  if (have_override) run_config("staged", sites, ModelRoots{data_root, repo, override_root});

  if (g_failures == 0) {
    std::cout << "atlas_scene_live_models_tests: " << g_checks << " checks passed\n";
    return 0;
  }
  std::cerr << "atlas_scene_live_models_tests: " << g_failures << " / " << g_checks << " failed\n";
  return 1;
}
