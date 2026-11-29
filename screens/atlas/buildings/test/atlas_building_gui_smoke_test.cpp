// Offscreen GUI smoke test for the Lore Atlas 3D Building Model Viewer (#278 U6, #285 U8c).
// Verifies:
//   1. Roadmap Rule 9: AtlasWidget opens cleanly WITHOUT constructing the 3D building viewer.
//   2. Opening directly on a given `building_id` (`open_building`) selects & frames that exact
//      building (not just the first building in the region), shows its name & confidence chips,
//      and keeps the full region building list intact.
//   3. Switching between buildings in the same region and opening on a pending/missing building id
//      displays the per-building missing-model placeholder while keeping sibling models clickable.
//   4. Regions with zero models still render the clean empty placeholder.
//   5. Orbit/zoom/reset, Moonlit/Warm Salon/Clay lighting presets, wireframe, and clean close work.

#include <QApplication>
#include <QCoreApplication>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "dashboard/testutil/isolated_settings.hpp"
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
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const auto repo_root = find_repo_root();
  EXPECT(!repo_root.empty());
  const std::string json = read_file(repo_root / "control/test/fixtures/lore_index_v0.json");
  EXPECT(!json.empty());

  // Seed a throwaway temp data root with 2 `.glb` models + 1 pending manifest entry under
  // `iron_conservatory`, and leave `sovereign_sanctum` empty.
  const auto tmp_data =
      std::filesystem::temp_directory_path() / "rp_atlas_building_gui_smoke";
  std::error_code ec;
  std::filesystem::remove_all(tmp_data, ec);
  const auto reg_dir = tmp_data / "atlas" / "models" / "iron_conservatory";
  std::filesystem::create_directories(reg_dir, ec);
  std::string glb_err;
  EXPECT(rp::dashboard::atlas_buildings::write_architectural_test_glb(
      reg_dir / "academy_courtyard.glb", 0, &glb_err));
  EXPECT(rp::dashboard::atlas_buildings::write_architectural_test_glb(
      reg_dir / "velvet_salon.glb", 1, &glb_err));
  {
    std::ofstream mf(reg_dir / "buildings.json");
    mf << R"({
      "buildings": [
        {
          "id": "academy_courtyard",
          "title": "Academy Courtyard",
          "file": "academy_courtyard.glb",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §5.3-5.4"
        },
        {
          "id": "academy_halls",
          "title": "Academy Halls",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "status": "Prompt approved — model pending"
        },
        {
          "id": "velvet_salon",
          "title": "Velvet Salon",
          "file": "velvet_salon.glb",
          "placement_confidence": "overseer",
          "coord_confidence": "drafted",
          "source": "lore_bible.md §3.1"
        }
      ]
    })";
  }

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

  // Open via region first, then exercise U8c `open_building(region_id, building_id)`.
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

  // U8c (#285): Open directly on the 3rd building (`velvet_salon`), NOT the 1st!
  viewer->set_reduced_motion(true);
  EXPECT(viewer->open_building(QStringLiteral("iron_conservatory"), QStringLiteral("velvet_salon"),
                               QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                               QStringLiteral("drafted")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_region_id() == QStringLiteral("iron_conservatory"));
  EXPECT(viewer->active_building_id() == QStringLiteral("velvet_salon"));
  EXPECT(viewer->catalog().buildings.size() == 3);  // Full region list preserved
  EXPECT(viewer->has_active_model());
  EXPECT(viewer->active_building_title().contains(QStringLiteral("Velvet Salon")));
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Overseer")));
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Drafted")));
  EXPECT(viewer->provenance_text().contains(QStringLiteral("nc_internal_only")));
  EXPECT(viewer->source_path_text().contains(QStringLiteral("velvet_salon.glb")));

  // Switch to a pending building (`academy_halls`) in the SAME region -> missing-model
  // placeholder names `Academy Halls` + expected path, while keeping all 3 buildings in the list.
  EXPECT(viewer->open_building(QStringLiteral("iron_conservatory"), QStringLiteral("academy_halls"),
                               QStringLiteral("The Iron Conservatory"), QStringLiteral("overseer"),
                               QStringLiteral("drafted")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_halls"));
  EXPECT(viewer->catalog().buildings.size() == 3);
  EXPECT(!viewer->has_active_model());
  EXPECT(viewer->model_error().isEmpty());
  EXPECT(viewer->placeholder_headline().contains(QStringLiteral("Academy Halls")));
  EXPECT(viewer->placeholder_hint().contains(QStringLiteral("iron_conservatory/academy_halls.glb")));

  // Switch back to `academy_courtyard` (sibling with a `.glb`) and exercise presets + wireframe.
  EXPECT(viewer->select_building(QStringLiteral("academy_courtyard")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_building_id() == QStringLiteral("academy_courtyard"));
  EXPECT(viewer->has_active_model());
  viewer->set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  EXPECT(viewer->lighting_preset() == rp::dashboard::atlas_buildings::LightingPreset::WarmSalon);
  viewer->set_lighting_preset(rp::dashboard::atlas_buildings::LightingPreset::Clay);
  EXPECT(viewer->lighting_preset() == rp::dashboard::atlas_buildings::LightingPreset::Clay);
  viewer->set_wireframe_enabled(true);
  EXPECT(viewer->wireframe_enabled());
  viewer->set_wireframe_enabled(false);
  viewer->reset_camera();
  QCoreApplication::processEvents();

  // Open on a building in an empty/inferred region (`sovereign_sanctum` / `sanctum_citadel`) ->
  // shows inferred/drafted confidence + clean missing-model placeholder naming `sanctum_citadel.glb`.
  EXPECT(viewer->open_building(
      QStringLiteral("sovereign_sanctum"), QStringLiteral("sanctum_citadel"),
      QStringLiteral("The Sovereign Sanctum"), QStringLiteral("inferred"), QStringLiteral("drafted"),
      QStringLiteral("Sanctum Citadel"), QStringLiteral("inferred"), QStringLiteral("drafted"),
      QStringLiteral("inferred from lore_bible.md §4")));
  QCoreApplication::processEvents();
  EXPECT(viewer->active_region_id() == QStringLiteral("sovereign_sanctum"));
  EXPECT(viewer->active_building_id() == QStringLiteral("sanctum_citadel"));
  EXPECT(!viewer->has_active_model());
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Inferred")));
  EXPECT(viewer->active_building_confidence_summary().contains(QStringLiteral("Drafted")));
  EXPECT(viewer->placeholder_headline().contains(QStringLiteral("Sanctum Citadel")));
  EXPECT(viewer->placeholder_hint().contains(
      QStringLiteral("sovereign_sanctum/sanctum_citadel.glb")));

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
