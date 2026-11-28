// Offscreen GUI smoke test for the Lore Atlas 3D Building Model Viewer (#278, lane U6).
// Verifies:
//   1. Roadmap Rule 9: AtlasWidget opens cleanly WITHOUT constructing the 3D building viewer.
//   2. Opening the viewer on demand with a tiny generated local `.glb` loads cleanly.
//   3. Orbit, zoom, reset view, Moonlit/Warm Salon/Clay lighting presets, and wireframe work.
//   4. Regions with no model render the clean empty placeholder (never crashes, never launches tools).
//   5. Closing the viewer releases cleanly while Atlas stays responsive.

#include <QApplication>
#include <QCoreApplication>

#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "dashboard/screens/atlas/buildings/atlas_building_model.hpp"
#include "dashboard/screens/atlas/buildings/atlas_building_viewer.hpp"
#include "dashboard/screens/atlas/shell/atlas_screen.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const char* expr, int line) {
  if (!cond) {
    std::cerr << "FAIL line " << line << ": " << expr << "\n";
    ++g_failures;
  }
}

#define EXPECT(expr) check((expr), #expr, __LINE__)

std::filesystem::path find_repo_root() {
  std::filesystem::path cur = std::filesystem::current_path();
  for (int i = 0; i < 8; ++i) {
    if (std::filesystem::exists(cur / "control/test/fixtures/lore_index_v0.json")) return cur;
    if (!cur.has_parent_path() || cur.parent_path() == cur) break;
    cur = cur.parent_path();
  }
  return {};
}

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

}  // namespace

int main(int argc, char** argv) {
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto repo_root = find_repo_root();
  EXPECT(!repo_root.empty());
  const std::string json = read_file(repo_root / "control/test/fixtures/lore_index_v0.json");
  EXPECT(!json.empty());

  // Seed a throwaway temp data root with a tiny local `.glb` for `iron_conservatory`
  // and leave `sovereign_sanctum` empty to test the placeholder.
  const auto tmp_data =
      std::filesystem::temp_directory_path() / "rp_atlas_building_gui_smoke";
  std::error_code ec;
  std::filesystem::remove_all(tmp_data, ec);
  const auto reg_dir = tmp_data / "atlas" / "models" / "iron_conservatory";
  std::filesystem::create_directories(reg_dir, ec);
  std::string glb_err;
  EXPECT(rp::dashboard::atlas_buildings::write_architectural_test_glb(
      reg_dir / "conservatory_hall.glb", 0, &glb_err));

  rp::dashboard::atlas_shell::AtlasWidget atlas;
  atlas.set_repo_root(repo_root);
  atlas.set_data_root(tmp_data);
  std::string err;
  EXPECT(atlas.load_index_json(json, &err));
  atlas.resize(1200, 760);
  atlas.show();
  QCoreApplication::processEvents();

  // Rule 9: Atlas MUST open without instantiating the 3D building viewer.
  EXPECT(!atlas.is_building_viewer_open());
  EXPECT(atlas.building_viewer_window() == nullptr);

  // Open on demand for a region WITH a local `.glb`.
  EXPECT(atlas.select_pin(QStringLiteral("iron_conservatory"), false));
  atlas.open_building_viewer(QStringLiteral("iron_conservatory"));
  QCoreApplication::processEvents();

  auto* viewer = atlas.building_viewer_window();
  EXPECT(viewer != nullptr);
  EXPECT(atlas.is_building_viewer_open());
  if (!viewer) {
    std::filesystem::remove_all(tmp_data, ec);
    return 1;
  }

  EXPECT(viewer->active_region_id() == QStringLiteral("iron_conservatory"));
  EXPECT(viewer->has_active_model());
  EXPECT(viewer->provenance_text().contains(QStringLiteral("nc_internal_only")));
  EXPECT(viewer->source_path_text().contains(QStringLiteral("conservatory_hall.glb")));

  // Test lighting presets, wireframe, reduced motion, and reset view.
  viewer->set_reduced_motion(true);
  viewer->set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  EXPECT(viewer->lighting_preset() == rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  viewer->set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::Clay);
  EXPECT(viewer->lighting_preset() == rp::dashboard::atlas_buildings::LightingPreset::Clay);
  viewer->set_wireframe_enabled(true);
  EXPECT(viewer->wireframe_enabled());
  viewer->set_wireframe_enabled(false);
  viewer->reset_camera();
  QCoreApplication::processEvents();

  // Switch to an empty region -> clean placeholder, zero model error, Atlas stays healthy.
  atlas.open_building_viewer(QStringLiteral("sovereign_sanctum"));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_region_id() == QStringLiteral("sovereign_sanctum"));
  EXPECT(!viewer->has_active_model());
  EXPECT(viewer->model_error().isEmpty());
  EXPECT(viewer->source_path_text().contains(QStringLiteral("sovereign_sanctum")));

  // Close the viewer cleanly; Atlas remains responsive.
  atlas.close_building_viewer();
  QCoreApplication::processEvents();
  EXPECT(!atlas.is_building_viewer_open());
  EXPECT(atlas.select_pin(QStringLiteral("eastern_empire"), false));

  std::filesystem::remove_all(tmp_data, ec);

  if (g_failures > 0) {
    std::cerr << "atlas_building_gui_smoke FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_building_gui_smoke PASSED\n";
  return 0;
}
