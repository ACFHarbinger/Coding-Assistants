// Qt-free unit tests for the Lore Atlas 3D Building Model Viewer core (#278 U6, #285 U8c).
// Runs in both full Qt builds and `core-only` (Qt-free) builds.

#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

#ifdef RP_BUILDING_TEST_HAS_SCENE
#include "dashboard/screens/atlas/scene/scene_placement.hpp"
#endif

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace {

using namespace rp::dashboard::atlas_buildings;

int g_failures = 0;

void check(bool cond, const char* expr, int line) {
  if (!cond) {
    std::cerr << "FAIL line " << line << ": " << expr << "\n";
    ++g_failures;
  }
}

#define EXPECT(expr) check((expr), #expr, __LINE__)

void test_slugs_and_path_validation(const std::filesystem::path& tmp_root) {
  EXPECT(sanitize_slug("iron_conservatory") == "iron_conservatory");
  EXPECT(sanitize_slug("../evil/path") == "evilpath");
  EXPECT(humanize_slug("conservatory_hall") == "Conservatory Hall");
  EXPECT(humanize_slug("velvet-salon-wing") == "Velvet Salon Wing");

  EXPECT(display_building_confidence("overseer") == "Overseer");
  EXPECT(display_building_confidence("overseer_reviewed") == "Reviewed");
  EXPECT(display_building_confidence("inferred") == "Inferred");
  EXPECT(display_building_confidence("drafted") == "Drafted");
  EXPECT(display_building_confidence("open") == "Open (?)");
  EXPECT(display_building_confidence("") == "?");

  std::string err;
  EXPECT(!validate_local_gltf_path("https://example.com/model.glb", {}, &err));
  EXPECT(!validate_local_gltf_path("http://127.0.0.1:8877/model.glb", {}, &err));
  EXPECT(!validate_local_gltf_path(tmp_root / "../outside.glb", tmp_root, &err));
  EXPECT(!validate_local_gltf_path(tmp_root / "not_a_model.png", tmp_root, &err));
  EXPECT(!validate_local_gltf_path(tmp_root / "missing.glb", tmp_root, &err));
}

void test_glb_generation_and_discovery(const std::filesystem::path& tmp_root) {
  const auto reg_dir = tmp_root / "atlas" / "models" / "iron_conservatory";
  std::filesystem::create_directories(reg_dir);

  const auto hall_glb = reg_dir / "academy_courtyard.glb";
  const auto salon_glb = reg_dir / "velvet_salon.glb";
  std::string err;
  EXPECT(write_architectural_test_glb(hall_glb, 0, &err));
  EXPECT(write_architectural_test_glb(salon_glb, 1, &err));

  EXPECT(validate_local_gltf_path(hall_glb, reg_dir, &err));
  const GlbProbeResult p0 = probe_gltf_file(hall_glb);
  EXPECT(p0.ok);
  EXPECT(p0.is_binary_glb);
  EXPECT(p0.gltf_major_version == 2);
  EXPECT(p0.mesh_count == 1);
  EXPECT(p0.triangle_count >= 100);
  EXPECT(p0.file_size_bytes > 500);

  // Seed a synthetic U8a `world_map.json` in a temp repo root to verify per-building
  // title, placement_confidence, coord_confidence, and source enrichment (#283/#285).
  const auto fake_repo = tmp_root / "repo";
  std::filesystem::create_directories(fake_repo / "game" / "data" / "world_map");
  {
    std::ofstream wf(fake_repo / "game" / "data" / "world_map" / "world_map.json");
    wf << R"JSON({
      "schema_version": 1,
      "continent": {
        "regions": [
          {
            "id": "iron_conservatory",
            "title": "The Iron Conservatory",
            "placement_confidence": "overseer",
            "coord_confidence": "drafted",
            "buildings": [
              {
                "id": "academy_courtyard",
                "title": "Academy Courtyard",
                "kind": "courtyard",
                "world_uv": [0.581, 0.254],
                "placement_confidence": "overseer",
                "coord_confidence": "drafted",
                "source": "lore_bible.md §5.3-5.4"
              },
              {
                "id": "academy_halls",
                "title": "Academy Halls",
                "world_uv": [0.594, 0.258],
                "placement_confidence": "overseer",
                "coord_confidence": "drafted",
                "source": "lore_bible.md §3.1"
              },
              {
                "id": "velvet_salon",
                "title": "Velvet Salon",
                "world_uv": [0.606, 0.268],
                "placement_confidence": "overseer",
                "coord_confidence": "drafted",
                "source": "lore_bible.md §3.1 (velvet salon)"
              }
            ]
          },
          {
            "id": "sovereign_sanctum",
            "title": "The Sovereign Sanctum",
            "placement_confidence": "inferred",
            "coord_confidence": "drafted",
            "buildings": [
              {
                "id": "sanctum_citadel",
                "title": "Sanctum Citadel",
                "world_uv": [0.701, 0.281],
                "placement_confidence": "inferred",
                "coord_confidence": "drafted",
                "source": "inferred from lore_bible.md §4"
              }
            ]
          }
        ]
      }
    })JSON";
  }

  auto cat = discover_region_buildings(
      "iron_conservatory", "The Iron Conservatory", "overseer", "drafted", tmp_root, fake_repo);
  EXPECT(cat.region_id == "iron_conservatory");
  EXPECT(cat.region_title == "The Iron Conservatory");
  EXPECT(cat.has_any_model());
  EXPECT(cat.buildings.size() == 3);

  // Disk-present buildings are enriched with U8a title + confidence + source.
  const int cidx = find_building_index(cat, "academy_courtyard");
  const int vidx = find_building_index(cat, "velvet_salon");
  const int hidx = find_building_index(cat, "academy_halls");
  EXPECT(cidx >= 0 && cat.buildings[static_cast<std::size_t>(cidx)].has_model);
  EXPECT(cidx >= 0 && cat.buildings[static_cast<std::size_t>(cidx)].has_world_uv);
  EXPECT(cidx >= 0 &&
         std::abs(cat.buildings[static_cast<std::size_t>(cidx)].world_u - 0.581) < 1e-9);
  EXPECT(cidx >= 0 &&
         cat.buildings[static_cast<std::size_t>(cidx)].kind == "courtyard");
  EXPECT(cidx >= 0 &&
         cat.buildings[static_cast<std::size_t>(cidx)].placement_confidence == "overseer");
  EXPECT(cidx >= 0 &&
         cat.buildings[static_cast<std::size_t>(cidx)].coord_confidence == "drafted");
  EXPECT(vidx >= 0 && cat.buildings[static_cast<std::size_t>(vidx)].has_model);
  EXPECT(vidx >= 0 && cat.buildings[static_cast<std::size_t>(vidx)].title == "Velvet Salon");
  // Pending building declared in world_map.json with no .glb yet appears cleanly in region list.
  EXPECT(hidx >= 0 && !cat.buildings[static_cast<std::size_t>(hidx)].has_model);
  EXPECT(hidx >= 0 && cat.buildings[static_cast<std::size_t>(hidx)].title == "Academy Halls");

  // ensure_building_entry on an existing id preserves list size and returns its exact index.
  EXPECT(ensure_building_entry(cat, "velvet_salon") == vidx);
  EXPECT(cat.buildings.size() == 3);

  // ensure_building_entry on a brand-new unknown id appends a clean pending placeholder while
  // keeping all sibling region buildings intact (never inventing confidence when omitted).
  const int new_idx = ensure_building_entry(cat, "watch_tower", "Watch Tower");
  EXPECT(new_idx == 3);
  EXPECT(cat.buildings.size() == 4);
  EXPECT(!cat.buildings[3].has_model);
  EXPECT(cat.buildings[3].placement_confidence.empty());
  EXPECT(cat.buildings[3].display_path.find("iron_conservatory/watch_tower.glb") !=
         std::string::npos);

  // Inferred region building preserves `inferred` / `drafted` verbatim with no model on disk.
  const auto sanctum_cat = discover_region_buildings(
      "sovereign_sanctum", "The Sovereign Sanctum", "inferred", "drafted", tmp_root, fake_repo);
  EXPECT(!sanctum_cat.has_any_model());
  EXPECT(sanctum_cat.buildings.size() == 1);
  EXPECT(sanctum_cat.buildings[0].id == "sanctum_citadel");
  EXPECT(sanctum_cat.buildings[0].placement_confidence == "inferred");
  EXPECT(sanctum_cat.buildings[0].coord_confidence == "drafted");

  // Completely empty region with no world_map buildings and no disk models.
  const auto empty_cat = discover_region_buildings(
      "feline_homeland", "Feline Homeland", "overseer", "overseer_reviewed", tmp_root, fake_repo);
  EXPECT(!empty_cat.has_any_model());
  EXPECT(empty_cat.buildings.empty());
  EXPECT(empty_cat.expected_dir_hint.find("feline_homeland") != std::string::npos);

  // Corrupt GLB rejected cleanly.
  const auto bad_glb = reg_dir / "corrupt.glb";
  {
    std::ofstream bf(bad_glb, std::ios::binary);
    bf << "NOT_A_VALID_GLB_HEADER_BYTES";
  }
  const GlbProbeResult pbad = probe_gltf_file(bad_glb);
  EXPECT(!pbad.ok);

  EXPECT(is_lod_or_kit_stem("academy_courtyard_lod1"));
  EXPECT(is_lod_or_kit_stem("street_surroundings"));
  EXPECT(!is_lod_or_kit_stem("academy_courtyard"));
  std::string lod_err;
  const auto lod1 = reg_dir / "academy_courtyard_lod1.glb";
  EXPECT(write_architectural_test_glb(lod1, 3, &lod_err, 1));
  auto cat_lod = discover_region_buildings("iron_conservatory", "", "", "", tmp_root, fake_repo);
  EXPECT(find_building_index(cat_lod, "academy_courtyard_lod1") < 0);

  const auto lod0p = tmp_root / "lod0.glb";
  const auto lod2p = tmp_root / "lod2.glb";
  EXPECT(write_architectural_test_glb(lod0p, 2, &lod_err, 0));
  EXPECT(write_architectural_test_glb(lod2p, 2, &lod_err, 2));
  const GlbProbeResult p_lod0 = probe_gltf_file(lod0p);
  const GlbProbeResult p_lod2 = probe_gltf_file(lod2p);
  EXPECT(p_lod0.ok && p_lod2.ok);
  EXPECT(p_lod2.triangle_count < p_lod0.triangle_count);
  EXPECT(p_lod0.triangle_count <= kLod0MaxTriangles);
  EXPECT(p_lod2.triangle_count <= kLod2MaxTriangles);
}

void test_atlas_draft_models(const std::filesystem::path& data, const std::filesystem::path& repo,
                             bool create_fixtures) {
  struct Site { const char* region; const char* building; };
  for (const Site site : {Site{"eastern_island_offshoot", "island_harbour_town"},
                          Site{"iron_conservatory", "academy_courtyard"},
                          Site{"quicksilver_gallery", "gallery_hall"}}) {
    const auto path = data / "atlas" / "models" / site.region / (std::string(site.building) + ".glb");
    if (create_fixtures) {
      std::filesystem::create_directories(path.parent_path());
      std::string err;
      EXPECT(write_architectural_test_glb(path, 0, &err));
    }
    const auto catalog = discover_region_buildings(site.region, "", "", "", data, repo);
    const int index = find_building_index(catalog, site.building);
    EXPECT(index >= 0);
    if (index < 0) continue;
    const auto& entry = catalog.buildings.at(index);
    EXPECT(entry.has_model && entry.file_path == path);
    EXPECT(!entry.source.empty());
    EXPECT(probe_gltf_file(path).triangle_count > 0);
  }
}

void test_world_map_uv_and_overlap(const std::filesystem::path& repo) {
  std::vector<BuildingEntry> all;
  const auto wm = repo / "game" / "data" / "world_map" / "world_map.json";
  EXPECT(load_all_world_map_buildings(wm, all));
  EXPECT(!all.empty());
  for (const auto& e : all) {
    EXPECT(e.has_world_uv);
  }
#ifdef RP_BUILDING_TEST_HAS_SCENE
  using namespace rp::dashboard::atlas_scene;
  std::vector<BuildingSite> sites;
  EXPECT(load_world_map_sites(wm, "", sites));
  place_buildings(sites, 0.5, 0.5);
  EXPECT(all_coordinates_resolved(sites));
  EXPECT(find_overlaps(sites).empty());
#endif
}

void test_turntable_camera_math() {
  TurntableCamera3D cam;
  cam.frame_bounds({-4.0, 0.0, -3.0}, {4.0, 8.0, 3.0});
  const double d0 = cam.distance;
  EXPECT(d0 > 8.0);
  EXPECT(std::abs(cam.target.y - 4.0) < 0.1);

  const Vec3 e0 = cam.eye_position();
  EXPECT(std::isfinite(e0.x) && std::isfinite(e0.y) && std::isfinite(e0.z));

  cam.orbit_by(45.0, 150.0);
  EXPECT(std::abs(cam.pitch_deg - TurntableCamera3D::kMaxPitchDeg) < 1e-6);

  cam.zoom_by(0.05);
  EXPECT(cam.distance >= d0 * 0.24);
  cam.zoom_by(50.0);
  EXPECT(cam.distance <= d0 * 4.55);

  cam.pan_by(80.0, -40.0, 720.0);
  TurntableCamera3D dest = cam;
  dest.reset();
  const TurntableCamera3D snap = lerp_turntable(cam, dest, 0.15, true);
  EXPECT(std::abs(snap.distance - dest.distance) < 1e-6);
  EXPECT(std::abs(snap.yaw_deg - dest.yaw_deg) < 1e-6);
}

}  // namespace

int main(int argc, char** argv) {
  const auto tmp_root =
      std::filesystem::temp_directory_path() / "rp_atlas_building_core_test";
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  test_slugs_and_path_validation(tmp_root);
  test_glb_generation_and_discovery(tmp_root);
  const auto repo = std::filesystem::path(__FILE__).parent_path() / "../../../../..";
  if (argc == 2) test_atlas_draft_models(argv[1], repo, false);
  else test_atlas_draft_models(tmp_root / "drafts", repo, true);
  test_world_map_uv_and_overlap(repo);
  test_turntable_camera_math();

  std::filesystem::remove_all(tmp_root, ec);

  if (g_failures > 0) {
    std::cerr << "atlas_building_core_tests FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_building_core_tests PASSED\n";
  return 0;
}
