// Qt-free unit tests for the Lore Atlas 3D Building Model Viewer core (#278, lane U6).
// Runs in both full Qt builds and `core-only` (Qt-free) builds.

#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"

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

  const auto hall_glb = reg_dir / "conservatory_hall.glb";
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

  // Write optional region manifest declaring two linked models + one pending model.
  {
    std::ofstream mf(reg_dir / "buildings.json");
    mf << R"({
      "buildings": [
        {"id": "main_duelling_hall", "title": "Main Duelling Hall", "file": "conservatory_hall.glb"},
        {"id": "velvet_salon_wing", "title": "Velvet Salon Wing", "file": "velvet_salon.glb"},
        {"id": "causeway_belltower", "title": "Causeway Belltower", "status": "Prompt approved — model pending"}
      ]
    })";
  }

  const auto cat = discover_region_buildings(
      "iron_conservatory", "The Iron Conservatory", "overseer", "drafted", tmp_root);
  EXPECT(cat.region_id == "iron_conservatory");
  EXPECT(cat.region_title == "The Iron Conservatory");
  EXPECT(cat.has_any_model());
  EXPECT(cat.buildings.size() == 3);
  EXPECT(cat.buildings[0].id == "main_duelling_hall");
  EXPECT(cat.buildings[0].has_model);
  EXPECT(cat.buildings[0].provenance == ProvenanceKind::NcInternalOnly);
  EXPECT(cat.buildings[1].has_model);
  EXPECT(!cat.buildings[2].has_model);
  EXPECT(cat.buildings[2].title == "Causeway Belltower");

  // Empty region with no models produces clean catalog with expected_dir_hint.
  const auto empty_cat = discover_region_buildings(
      "sovereign_sanctum", "The Sovereign Sanctum", "inferred", "drafted", tmp_root);
  EXPECT(!empty_cat.has_any_model());
  EXPECT(empty_cat.buildings.empty());
  EXPECT(empty_cat.expected_dir_hint.find("sovereign_sanctum") != std::string::npos);

  // Corrupt GLB rejected cleanly.
  const auto bad_glb = reg_dir / "corrupt.glb";
  {
    std::ofstream bf(bad_glb, std::ios::binary);
    bf << "NOT_A_VALID_GLB_HEADER_BYTES";
  }
  const GlbProbeResult pbad = probe_gltf_file(bad_glb);
  EXPECT(!pbad.ok);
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

int main() {
  const auto tmp_root =
      std::filesystem::temp_directory_path() / "rp_atlas_building_core_test";
  std::error_code ec;
  std::filesystem::remove_all(tmp_root, ec);
  std::filesystem::create_directories(tmp_root, ec);

  test_slugs_and_path_validation(tmp_root);
  test_glb_generation_and_discovery(tmp_root);
  test_turntable_camera_math();

  std::filesystem::remove_all(tmp_root, ec);

  if (g_failures > 0) {
    std::cerr << "atlas_building_core_tests FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_building_core_tests PASSED\n";
  return 0;
}
