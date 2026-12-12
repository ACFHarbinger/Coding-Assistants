// Qt-free unit tests for the Lore Atlas 3D Building Model Viewer core (#278 U6, #285 U8c).
// Runs in both full Qt builds and `core-only` (Qt-free) builds.

#include "screens/atlas/buildings/atlas_building_mesh.hpp"
#include "screens/atlas/buildings/atlas_building_model.hpp"

#ifdef RP_BUILDING_TEST_HAS_SCENE
#include "screens/atlas/scene/scene_placement.hpp"
#endif

#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include "support/host_repo.hpp"

namespace {

using namespace rp::dashboard::atlas_buildings;

int g_failures = 0;
int g_checks = 0;

void check(bool cond, const char* expr, int line) {
  ++g_checks;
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
  // Kind-table (new-generation sized) footprints, every region together. The measured
  // per-model footprints are checked in atlas_scene_core_tests.
  EXPECT(find_overlaps(sites).empty());
  for (const auto& s : sites) {
    EXPECT(s.footprint.east_m >= 19.0 && s.footprint.south_m >= 19.0);  // not the old blockouts
  }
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

// Iso / Front / Back / Left / Right / Top: published angles, labels, and apply_view_preset.
// Iso follows the camera's framed defaults. The other five set yaw/pitch only.
void test_camera_view_presets() {
  struct Case {
    CameraViewPreset preset;
    const char* label;
    double yaw;
    double pitch;
  };
  const Case cases[] = {
      {CameraViewPreset::Iso, "Iso", 32.0, 22.0},
      {CameraViewPreset::Front, "Front", 0.0, 0.0},
      {CameraViewPreset::Back, "Back", 180.0, 0.0},
      {CameraViewPreset::Left, "Left", -90.0, 0.0},
      {CameraViewPreset::Right, "Right", 90.0, 0.0},
      {CameraViewPreset::Top, "Top", 0.0, TurntableCamera3D::kMaxPitchDeg},
  };
  for (const Case& c : cases) {
    const CameraAngles angles = camera_view_preset_angles(c.preset);
    EXPECT(std::abs(angles.yaw_deg - c.yaw) < 1e-9);
    EXPECT(std::abs(angles.pitch_deg - c.pitch) < 1e-9);
    EXPECT(camera_view_preset_label(c.preset) == c.label);
  }

  TurntableCamera3D cam;
  cam.frame_bounds({-2.0, 0.0, -2.0}, {2.0, 4.0, 2.0});
  cam.default_yaw_deg = 48.0;
  cam.default_pitch_deg = 18.0;
  cam.orbit_by(15.0, 8.0);
  const double distance = cam.distance;
  const Vec3 target = cam.target;

  cam.apply_view_preset(CameraViewPreset::Front);
  EXPECT(std::abs(cam.yaw_deg - 0.0) < 1e-9);
  EXPECT(std::abs(cam.pitch_deg - 0.0) < 1e-9);
  cam.apply_view_preset(CameraViewPreset::Back);
  EXPECT(std::abs(cam.yaw_deg - 180.0) < 1e-9);
  EXPECT(std::abs(cam.pitch_deg - 0.0) < 1e-9);
  cam.apply_view_preset(CameraViewPreset::Left);
  EXPECT(std::abs(cam.yaw_deg - (-90.0)) < 1e-9);
  EXPECT(std::abs(cam.pitch_deg - 0.0) < 1e-9);
  cam.apply_view_preset(CameraViewPreset::Right);
  EXPECT(std::abs(cam.yaw_deg - 90.0) < 1e-9);
  EXPECT(std::abs(cam.pitch_deg - 0.0) < 1e-9);
  cam.apply_view_preset(CameraViewPreset::Top);
  EXPECT(std::abs(cam.yaw_deg - 0.0) < 1e-9);
  EXPECT(std::abs(cam.pitch_deg - TurntableCamera3D::kMaxPitchDeg) < 1e-9);
  cam.apply_view_preset(CameraViewPreset::Iso);
  EXPECT(std::abs(cam.yaw_deg - 48.0) < 1e-9);
  EXPECT(std::abs(cam.pitch_deg - 18.0) < 1e-9);
  // Presets retarget yaw/pitch and leave the framed distance and look-at point alone.
  EXPECT(std::abs(cam.distance - distance) < 1e-9);
  EXPECT(std::abs(cam.target.x - target.x) < 1e-9);
  EXPECT(std::abs(cam.target.y - target.y) < 1e-9);
  EXPECT(std::abs(cam.target.z - target.z) < 1e-9);
}

void test_building_sidebar_filter() {
  BuildingEntry hall;
  hall.id = "academy_halls";
  hall.title = "Academy Halls";
  hall.kind = "hall";
  hall.file_path = "academy_halls.glb";
  BuildingEntry salon;
  salon.id = "velvet_salon";
  salon.title = "Velvet Salon";
  salon.kind = "salon";
  salon.file_path = "rooms/velvet_salon.glb";

  EXPECT(matches_building_filter(hall, ""));
  EXPECT(matches_building_filter(hall, " \t "));
  EXPECT(matches_building_filter(hall, "HALL"));
  EXPECT(matches_building_filter(hall, "academy_halls"));
  EXPECT(matches_building_filter(salon, "velvet_salon.glb"));
  EXPECT(!matches_building_filter(salon, "courtyard"));
  EXPECT(!matches_building_filter(hall, "salon"));

  RegionBuildingsCatalog catalog;
  catalog.buildings = {hall, salon};
  const std::vector<int> all = filter_building_indices(catalog, "  ");
  EXPECT(all.size() == 2 && all[0] == 0 && all[1] == 1);
  const std::vector<int> velvet = filter_building_indices(catalog, " Velvet ");
  EXPECT(velvet.size() == 1 && velvet[0] == 1);
  EXPECT(filter_building_indices(catalog, "no-such-building").empty());
}

// GLB mesh reader: counts match the header probe, bounds match the writer's geometry,
// node transforms apply, corrupt input fails cleanly.
void test_glb_mesh_reader(const std::filesystem::path& tmp_root) {
  const auto p = tmp_root / "mesh" / "hall.glb";
  std::string err;
  EXPECT(write_architectural_test_glb(p, 2, &err, 0));
  MeshData mesh;
  EXPECT(load_glb_mesh(p, mesh, &err));
  const GlbProbeResult probe = probe_gltf_file(p);
  EXPECT(probe.ok && mesh.triangle_count() == probe.triangle_count);
  EXPECT(mesh.positions.size() == static_cast<std::size_t>(mesh.triangle_count()) * 9);
  EXPECT(mesh.materials.size() == 3);  // StoneMasonry, WarmLanternGlass, default
  EXPECT(std::abs(mesh.materials[1].emissive[0] - 0.82f) < 1e-3f);
  // Variant 2 body is 10 m wide on a 0 m floor; the roof overhang is 10.6 m; crane at -6.3.
  EXPECT(std::abs(mesh.bounds_min.y) < 1e-4);
  EXPECT(mesh.bounds_max.x > 5.2 && mesh.bounds_min.x < -6.2);

  // max_triangles cap marks truncation.
  MeshData capped;
  EXPECT(load_glb_mesh(p, capped, &err, 10));
  EXPECT(capped.triangle_count() == 10 && capped.truncated);

  // Corrupt bytes: no crash, error text.
  std::vector<std::uint8_t> junk = {'g', 'l', 'T', 'F', 2, 0, 0, 0, 40, 0, 0, 0, 200, 0, 0, 0,
                                    'J', 'S', 'O', 'N'};
  junk.resize(40, 0);
  MeshData bad;
  std::string bad_err;
  EXPECT(!parse_glb_mesh(junk, bad, &bad_err) && !bad_err.empty() && bad.empty());
  std::vector<std::uint8_t> bytes;
  {
    std::ifstream in(p, std::ios::binary);
    bytes.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
  }
  // Truncate inside the BIN chunk: the chunk length check rejects it.
  std::vector<std::uint8_t> cut(bytes.begin(), bytes.begin() + static_cast<long>(bytes.size() - 64));
  // Header total length still claims the full size; min(total, size) bounds the walk.
  EXPECT(!parse_glb_mesh(cut, bad, &bad_err));

  // Node translation + scale applied: hand-written GLB with one triangle, node t=(10,0,0) s=2.
  const std::string json =
      R"({"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],)"
      R"("nodes":[{"mesh":0,"translation":[10,0,0],"scale":[2,2,2]}],)"
      R"("meshes":[{"primitives":[{"attributes":{"POSITION":0}}]}],)"
      R"("buffers":[{"byteLength":36}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36}],)"
      R"("accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3"}]})";
  std::string js = json;
  while (js.size() % 4) js.push_back(' ');
  const float verts[9] = {0, 0, 0, 1, 0, 0, 0, 1, 0};
  std::vector<std::uint8_t> glb;
  auto u32 = [&](std::uint32_t v) {
    for (int i = 0; i < 4; ++i) glb.push_back(static_cast<std::uint8_t>((v >> (8 * i)) & 0xFF));
  };
  u32(0x46546C67u);
  u32(2);
  u32(static_cast<std::uint32_t>(12 + 8 + js.size() + 8 + 36));
  u32(static_cast<std::uint32_t>(js.size()));
  u32(0x4E4F534Au);
  glb.insert(glb.end(), js.begin(), js.end());
  u32(36);
  u32(0x004E4942u);
  const auto* vb = reinterpret_cast<const std::uint8_t*>(verts);
  glb.insert(glb.end(), vb, vb + 36);
  MeshData tri;
  EXPECT(parse_glb_mesh(glb, tri, &err));
  EXPECT(tri.triangle_count() == 1);
  EXPECT(std::abs(tri.bounds_min.x - 10.0) < 1e-6 && std::abs(tri.bounds_max.x - 12.0) < 1e-6);
  EXPECT(std::abs(tri.bounds_max.y - 2.0) < 1e-6);
  EXPECT(tri.tri_material[0] == 0 && tri.materials.size() == 1);  // default material only
}

void test_lod_choice() {
  const auto tmp = std::filesystem::temp_directory_path() / "rp_atlas_lod_choice";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::string err;
  EXPECT(write_architectural_test_glb(tmp / "keep.glb", 3, &err, 0));
  EXPECT(write_architectural_test_glb(tmp / "keep_lod2.glb", 3, &err, 2));
  const LodSet partial = find_lod_files(tmp / "keep.glb");
  EXPECT(partial.has(0) && !partial.has(1) && partial.has(2) && partial.count() == 2);
  EXPECT(partial.summary() == "LOD0 · LOD2");
  EXPECT(find_lod_files(tmp / "missing.glb").count() == 0);
  EXPECT(find_lod_files(tmp / "missing.glb").summary() == "none");

  // Thresholds: 40 m / 100 m, scaled up by radius (3x / 8x).
  EXPECT(desired_lod_for_distance(10.0, 5.0) == 0);
  EXPECT(desired_lod_for_distance(39.9, 5.0) == 0);
  EXPECT(desired_lod_for_distance(40.0, 5.0) == 1);
  EXPECT(desired_lod_for_distance(99.0, 5.0) == 1);
  EXPECT(desired_lod_for_distance(100.0, 5.0) == 2);
  EXPECT(desired_lod_for_distance(50.0, 20.0) == 0);   // big building: LOD1 from 60 m
  EXPECT(desired_lod_for_distance(150.0, 20.0) == 1);  // LOD2 from 160 m
  EXPECT(desired_lod_for_distance(-5.0, 5.0) == 0);
  EXPECT(desired_lod_for_distance(std::nan(""), 5.0) == 0);

  LodSet full;
  full.levels[0] = "a.glb";
  full.levels[1] = "a_lod1.glb";
  full.levels[2] = "a_lod2.glb";
  EXPECT(choose_lod(10.0, 5.0, full) == 0);
  EXPECT(choose_lod(60.0, 5.0, full) == 1);
  EXPECT(choose_lod(500.0, 5.0, full) == 2);
  // Missing LOD1 at mid distance: prefer the finer LOD0 over the coarser LOD2.
  EXPECT(choose_lod(60.0, 5.0, partial) == 0);
  EXPECT(choose_lod(500.0, 5.0, partial) == 2);
  LodSet only0;
  only0.levels[0] = "b.glb";
  EXPECT(choose_lod(500.0, 5.0, only0) == 0);
  LodSet only2;
  only2.levels[2] = "c_lod2.glb";
  EXPECT(choose_lod(5.0, 5.0, only2) == 2);  // nothing finer: fall back coarser
  EXPECT(choose_lod(5.0, 5.0, LodSet{}) == -1);
  EXPECT(choose_available_lod(7, full) == 2);
  EXPECT(choose_available_lod(-3, full) == 0);
  std::filesystem::remove_all(tmp, ec);
}

void test_override_precedence() {
  const auto tmp = std::filesystem::temp_directory_path() / "rp_atlas_override_precedence";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  const auto data = tmp / "data";
  const auto repo = tmp / "repo";
  const auto over = tmp / "staged";
  const auto dreg = data / "atlas" / "models" / "harbour";
  const auto rreg = repo / "game" / "art" / "models" / "atlas" / "harbour";
  const auto oreg = over / "harbour";
  std::string err;
  // shared: in all three; cleared: repo + data; plain: data only; staged_only: override only.
  for (const auto& d : {dreg, rreg, oreg}) EXPECT(write_architectural_test_glb(d / "shared.glb", 0, &err));
  EXPECT(write_architectural_test_glb(rreg / "cleared.glb", 1, &err));
  EXPECT(write_architectural_test_glb(dreg / "cleared.glb", 1, &err));
  EXPECT(write_architectural_test_glb(dreg / "plain.glb", 2, &err));
  EXPECT(write_architectural_test_glb(oreg / "staged_only.glb", 3, &err));
  EXPECT(write_architectural_test_glb(oreg / "staged_only_lod1.glb", 3, &err, 1));

  auto prov_of = [](const RegionBuildingsCatalog& c, const char* id) {
    const int i = find_building_index(c, id);
    return i < 0 ? ProvenanceKind::Unknown : c.buildings[static_cast<std::size_t>(i)].provenance;
  };
  const auto no_override = discover_region_buildings("harbour", "", "", "", data, repo);
  EXPECT(prov_of(no_override, "shared") == ProvenanceKind::RepoCleared);   // repo before data
  EXPECT(prov_of(no_override, "cleared") == ProvenanceKind::RepoCleared);
  EXPECT(prov_of(no_override, "plain") == ProvenanceKind::NcInternalOnly);
  EXPECT(find_building_index(no_override, "staged_only") < 0);

  const auto with_override = discover_region_buildings("harbour", "", "", "", data, repo, over);
  EXPECT(prov_of(with_override, "shared") == ProvenanceKind::StagedPreview);  // override first
  EXPECT(prov_of(with_override, "cleared") == ProvenanceKind::RepoCleared);
  EXPECT(prov_of(with_override, "plain") == ProvenanceKind::NcInternalOnly);
  EXPECT(prov_of(with_override, "staged_only") == ProvenanceKind::StagedPreview);
  EXPECT(find_building_index(with_override, "staged_only_lod1") < 0);  // LOD sidecar not a building
  const int si = find_building_index(with_override, "shared");
  EXPECT(si >= 0 && with_override.buildings[static_cast<std::size_t>(si)].display_path ==
                        "$RP_ATLAS_MODELS_DIR/harbour/shared.glb");
  const int so = find_building_index(with_override, "staged_only");
  EXPECT(so >= 0 && find_lod_files(with_override.buildings[static_cast<std::size_t>(so)].file_path)
                            .count() == 2);
  // Nested staged layout `<region>/<id>/<id>.glb` with LODs + stats.json in that folder.
  EXPECT(write_architectural_test_glb(oreg / "nested_hall" / "nested_hall.glb", 4, &err));
  EXPECT(write_architectural_test_glb(oreg / "nested_hall" / "nested_hall_lod1.glb", 4, &err, 1));
  { std::ofstream(oreg / "nested_hall" / "stats.json") << R"({"triangles":99})"; }
  // A nested copy of `plain` in the data dir loses to the flat data-dir file.
  EXPECT(write_architectural_test_glb(dreg / "plain" / "plain.glb", 0, &err));
  const auto nested_cat = discover_region_buildings("harbour", "", "", "", data, repo, over);
  const int ni = find_building_index(nested_cat, "nested_hall");
  EXPECT(ni >= 0);
  if (ni >= 0) {
    const auto& nb = nested_cat.buildings[static_cast<std::size_t>(ni)];
    EXPECT(nb.has_model && nb.provenance == ProvenanceKind::StagedPreview);
    EXPECT(nb.display_path == "$RP_ATLAS_MODELS_DIR/harbour/nested_hall/nested_hall.glb");
    EXPECT(find_lod_files(nb.file_path).count() == 2);
    ModelStats ns;
    EXPECT(load_model_stats(nb.file_path, ns, &err) && ns.triangles == 99);
  }
  const int pi = find_building_index(nested_cat, "plain");
  EXPECT(pi >= 0 && nested_cat.buildings[static_cast<std::size_t>(pi)].file_path.parent_path() == dreg);
  EXPECT(provenance_label(ProvenanceKind::StagedPreview).find("RP_ATLAS_MODELS_DIR") !=
         std::string::npos);

  // Env resolution: set to a dir -> that dir; unset / not a dir -> empty.
  const char* prev = std::getenv(kModelsOverrideEnv);
  const std::string saved = prev ? prev : "";
  setenv(kModelsOverrideEnv, over.string().c_str(), 1);
  EXPECT(resolve_models_override_root() == over);
  setenv(kModelsOverrideEnv, (tmp / "nope").string().c_str(), 1);
  EXPECT(resolve_models_override_root().empty());
  unsetenv(kModelsOverrideEnv);
  EXPECT(resolve_models_override_root().empty());
  if (prev) setenv(kModelsOverrideEnv, saved.c_str(), 1);
  std::filesystem::remove_all(tmp, ec);
}

void test_stats_parsing() {
  ModelStats st;
  std::string err;
  EXPECT(parse_model_stats_json(
      R"({"triangles":22434,"footprint_metres":[20.0,20.0],"under_budget":true,)"
      R"("glb_bytes":1221648,"ratio":0.375,"seed":27011,"note":"hand-made",)"
      R"("lods":{"lod1":8000,"lod2":1500},"objects":[1,2,3,4,5]})",
      st, &err));
  EXPECT(st.triangles == 22434);
  EXPECT(std::abs(st.footprint_x_m - 20.0) < 1e-9 && std::abs(st.footprint_z_m - 20.0) < 1e-9);
  auto field = [&](const std::string& k) {
    for (const auto& [fk, fv] : st.fields) {
      if (fk == k) return fv;
    }
    return std::string("<missing>");
  };
  EXPECT(field("triangles") == "22434");
  EXPECT(field("footprint_metres") == "20 × 20");
  EXPECT(field("under_budget") == "yes");
  EXPECT(field("ratio") == "0.38");
  EXPECT(field("note") == "hand-made");
  EXPECT(field("lods.lod1") == "8000");
  EXPECT(field("objects") == "[5 items]");
  EXPECT(!parse_model_stats_json("[1,2]", st, &err));
  EXPECT(!parse_model_stats_json("{not json", st, &err) && !err.empty());
  EXPECT(st.height_m < 0.0);  // no height_metres in the first file

  // Staged Blender stats: footprint_metres [x, z] + height_metres feed the scene footprint.
  ModelStats staged;
  EXPECT(parse_model_stats_json(
      R"({"footprint_metres":[37.41,33.29],"height_metres":13.45,"triangles":{"lod0":24402}})",
      staged, &err));
  EXPECT(staged.has_footprint() && std::abs(staged.footprint_x_m - 37.41) < 1e-9 &&
         std::abs(staged.footprint_z_m - 33.29) < 1e-9 && std::abs(staged.height_m - 13.45) < 1e-9);
  ModelStats junk_sizes;
  EXPECT(parse_model_stats_json(R"({"footprint_metres":[-4,0],"height_metres":"tall"})",
                                junk_sizes, &err));
  EXPECT(!junk_sizes.has_footprint() && junk_sizes.height_m < 0.0);

  // Only a stats file that can belong to this one model may size its footprint.
  const std::filesystem::path flat_glb = "/m/annex/sparring.glb";
  const std::filesystem::path nested_glb = "/m/annex/sparring/sparring.glb";
  EXPECT(stats_file_is_per_model(flat_glb, "/m/annex/sparring.stats.json"));
  EXPECT(stats_file_is_per_model(flat_glb, "/m/annex/sparring_stats.json"));
  EXPECT(!stats_file_is_per_model(flat_glb, "/m/annex/stats.json"));        // shared folder
  EXPECT(!stats_file_is_per_model(flat_glb, "/m/annex/scene_stats.json"));  // shared folder
  EXPECT(stats_file_is_per_model(nested_glb, "/m/annex/sparring/stats.json"));
  EXPECT(!stats_file_is_per_model(nested_glb, "/m/annex/stats.json"));      // other folder
  EXPECT(!stats_file_is_per_model(flat_glb, ""));

  // What the file says about itself: building_id / region_id (staged stats carry both).
  ModelStats ids;
  EXPECT(parse_model_stats_json(
      R"({"building_id":"sparring","region_id":"annex","footprint_metres":[27.73,20.44]})", ids, &err));
  EXPECT(ids.building_id == "sparring" && ids.region_id == "annex");
  ids.path = "/m/annex/sparring/stats.json";
  EXPECT(stats_file_is_per_model(nested_glb, ids));
  ModelStats other = ids;
  other.building_id = "annex_compound";  // a copied stats.json naming another building
  EXPECT(!stats_file_is_per_model(nested_glb, other));
  // A flat model named after its region (building id == region id) beside the region-wide
  // stats.json: the folder test alone takes it for the nested layout; the ids do not.
  const std::filesystem::path region_named = "/m/sovereign_sanctum/sovereign_sanctum.glb";
  ModelStats region_wide;
  EXPECT(parse_model_stats_json(R"({"region_id":"sovereign_sanctum","footprint_metres":[99,99]})",
                                region_wide, &err));
  region_wide.path = "/m/sovereign_sanctum/stats.json";
  EXPECT(stats_file_is_per_model(region_named, region_wide.path));  // path alone: ambiguous
  EXPECT(!stats_file_is_per_model(region_named, region_wide));
  ModelStats own = region_wide;
  own.building_id = "sovereign_sanctum";  // a real per-model file for that id is still used
  EXPECT(stats_file_is_per_model(region_named, own));
  ModelStats legacy;  // no ids at all: the folder layout decides, as before
  legacy.path = "/m/annex/sparring/stats.json";
  EXPECT(stats_file_is_per_model(nested_glb, legacy));
  legacy.path = "/m/annex/stats.json";
  EXPECT(!stats_file_is_per_model(flat_glb, legacy));

  // File lookup order beside the GLB.
  const auto tmp = std::filesystem::temp_directory_path() / "rp_atlas_stats_lookup";
  std::error_code ec;
  std::filesystem::remove_all(tmp, ec);
  std::filesystem::create_directories(tmp, ec);
  const auto glb = tmp / "corner.glb";
  EXPECT(write_architectural_test_glb(glb, 0, &err));
  EXPECT(find_stats_json(glb).empty());
  ModelStats none;
  EXPECT(!load_model_stats(glb, none, &err) && !none.present());
  { std::ofstream(tmp / "scene_stats.json") << R"({"triangles":11})"; }
  EXPECT(find_stats_json(glb).filename() == "scene_stats.json");
  { std::ofstream(tmp / "corner.stats.json") << R"({"triangles":12,"seed":7})"; }
  EXPECT(find_stats_json(glb).filename() == "corner.stats.json");
  ModelStats got;
  EXPECT(load_model_stats(glb, got, &err) && got.present() && got.triangles == 12);

  const BuildingModelInfo info = describe_model_file(glb);
  EXPECT(info.ok && info.triangles == probe_gltf_file(glb).triangle_count);
  EXPECT(info.lods.count() == 1 && info.lod_triangles[0] == info.triangles && info.lod_triangles[1] == -1);
  EXPECT(info.has_bounds && info.size_m.y > 1.0 && info.size_m.x > 1.0);
  EXPECT(info.stats.present() && info.stats.triangles == 12);
  EXPECT(info.material_count == 2);
  { std::ofstream(tmp / "corner.stats.json") << "{broken"; }
  const BuildingModelInfo bad = describe_model_file(glb);
  EXPECT(!bad.stats.present() && !bad.stats_error.empty());
  std::filesystem::remove_all(tmp, ec);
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
  const std::filesystem::path repo(RP_ATLAS_REPO_ROOT);
  if (rp::dashboard::test::host_has_world_map(repo)) {
    if (argc == 2) test_atlas_draft_models(argv[1], repo, false);
    else test_atlas_draft_models(tmp_root / "drafts", repo, true);
    test_world_map_uv_and_overlap(repo);
  } else {
    std::cout << "SKIPPED the draft-model and world_map checks: the host repository's game/data is not at "
              << repo.string() << "\n";
  }
  test_turntable_camera_math();
  test_camera_view_presets();
  test_building_sidebar_filter();
  test_glb_mesh_reader(tmp_root);
  test_lod_choice();
  test_override_precedence();
  test_stats_parsing();

  std::filesystem::remove_all(tmp_root, ec);

  if (g_failures > 0) {
    std::cerr << "atlas_building_core_tests FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_building_core_tests PASSED (" << g_checks << " checks)\n";
  return 0;
}
