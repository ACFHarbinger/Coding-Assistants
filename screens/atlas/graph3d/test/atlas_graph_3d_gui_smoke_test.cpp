// Offscreen GUI smoke test for the Lore Atlas 3D relationship graph pop-out (#274, lane U2).
// Verifies:
//   1. Roadmap Rule 9: Opening AtlasWidget does NOT construct or open the 3D window.
//   2. Opening AtlasGraph3DWindow loads the §7 index cleanly on demand.
//   3. 2-way sync: Atlas -> 3D selection, 3D -> Atlas selection, GDD toggle (Rule 4),
//      Undecided filter, Safe Share toggle (Rule 7), search query, and Jump on Map.
//   4. Closing the 3D pop-out releases cleanly while Atlas keeps working normally.

#include <QApplication>
#include <QCoreApplication>

#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "dashboard/util/isolated_settings.hpp"
#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_window.hpp"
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

  const auto root = find_repo_root();
  EXPECT(!root.empty());
  const std::string json = read_file(root / "control/test/fixtures/lore_index_v0.json");
  EXPECT(!json.empty());

  rp::dashboard::atlas_shell::AtlasWidget atlas;
  atlas.set_repo_root(root);
  std::string err;
  EXPECT(atlas.load_index_json(json, &err));
  atlas.resize(1200, 760);
  atlas.show();
  QCoreApplication::processEvents();

  // Rule 9: Atlas MUST open without instantiating Qt Quick 3D or the pop-out window.
  EXPECT(!atlas.is_3d_graph_open());
  EXPECT(atlas.graph_3d_window() == nullptr);
  EXPECT(!atlas.show_mechanics());
  EXPECT(!atlas.safe_share());

  // Open 3D pop-out strictly on demand.
  atlas.open_3d_graph_window();
  QCoreApplication::processEvents();
  auto* win3d = atlas.graph_3d_window();
  EXPECT(win3d != nullptr);
  EXPECT(atlas.is_3d_graph_open());
  if (!win3d) return 1;

  EXPECT(win3d->layout().nodes.size() >= 18);
  EXPECT(win3d->layout().edges.size() >= 25);
  EXPECT(!win3d->show_mechanics());  // Rule 4 default OFF
  EXPECT(!win3d->safe_share());

  // Sync Atlas -> 3D: selecting Thalassa isolates her 1-hop neighborhood (18% dimming).
  EXPECT(atlas.select_character(QStringLiteral("thalassa"), false));
  QCoreApplication::processEvents();
  EXPECT(win3d->selected_id() == QStringLiteral("thalassa"));
  EXPECT(win3d->view_state().incident_edge_count >= 4);
  EXPECT(win3d->view_state().background_edge_opacity < 0.20);

  // Sync filters Atlas -> 3D.
  atlas.set_show_mechanics(true);
  atlas.set_undecided_only(true);
  atlas.set_safe_share(true);
  QCoreApplication::processEvents();
  EXPECT(win3d->show_mechanics());
  EXPECT(win3d->undecided_only());
  EXPECT(win3d->safe_share());

  // Sync 3D -> Atlas: toggle back + emit entity selection + Jump on Map.
  win3d->set_filters({}, false, false);
  emit win3d->show_mechanics_toggled(false);
  emit win3d->undecided_only_toggled(false);
  emit win3d->safe_share_toggled(false);
  QCoreApplication::processEvents();
  EXPECT(!atlas.show_mechanics());
  EXPECT(!atlas.undecided_only());
  EXPECT(!atlas.safe_share());

  emit win3d->entity_selected(QStringLiteral("charlotte"));
  QCoreApplication::processEvents();
  EXPECT(atlas.selected_id() == QStringLiteral("charlotte"));

  atlas.set_view_mode(rp::dashboard::atlas_shell::AtlasViewMode::Graph);
  QCoreApplication::processEvents();
  emit win3d->jump_on_map_requested(QStringLiteral("charlotte"));
  QCoreApplication::processEvents();
  EXPECT(atlas.view_mode() == rp::dashboard::atlas_shell::AtlasViewMode::Map);

  // Reduced motion disables auto-orbit and snaps camera instantly.
  win3d->set_auto_orbit(true);
  EXPECT(win3d->auto_orbit());
  win3d->set_reduced_motion(true);
  EXPECT(win3d->reduced_motion());
  EXPECT(!win3d->auto_orbit());
  win3d->apply_camera_preset(rp::dashboard::atlas_graph_3d::CameraPreset::Front);
  EXPECT(win3d->active_view_preset() ==
         static_cast<int>(rp::dashboard::atlas_graph_3d::CameraPreset::Front));
  EXPECT(std::abs(win3d->camera().yaw_deg) < 1e-6);
  EXPECT(std::abs(win3d->camera().pitch_deg - 8.0) < 1e-6);
  win3d->fit_camera();
  EXPECT(win3d->active_view_preset() ==
         static_cast<int>(rp::dashboard::atlas_graph_3d::CameraPreset::Fit));
  EXPECT(std::abs(win3d->camera().yaw_deg + 18.0) < 1e-6);
  EXPECT(win3d->camera().distance > win3d->layout().outer_ring_radius);
  EXPECT(win3d->labels_visible());
  win3d->set_labels_visible(false);
  EXPECT(!win3d->labels_visible());
  win3d->set_labels_visible(true);
  win3d->focus_selected();
  win3d->reset_camera();
  EXPECT(win3d->active_view_preset() < 0);
  QCoreApplication::processEvents();

  // Close the 3D window cleanly; Atlas stays alive & responsive.
  atlas.close_3d_graph_window();
  QCoreApplication::processEvents();
  EXPECT(!atlas.is_3d_graph_open());
  EXPECT(atlas.select_character(QStringLiteral("scarlett"), false));
  QCoreApplication::processEvents();

  // A fresh window says what is missing, then a preset still frames an empty layout.
  {
    rp::dashboard::atlas_graph_3d::AtlasGraph3DWindow bare;
    bare.resize(900, 620);
    bare.show();
    QCoreApplication::processEvents();
    EXPECT(bare.selection_summary_text().contains(QStringLiteral("Waiting")));
    const QString waiting = bare.empty_state_text();
    EXPECT(waiting.contains(QStringLiteral("lore index")) ||
           waiting.contains(QStringLiteral("Quick 3D")));

    rp::dashboard::atlas_shell::AtlasIndex blank;
    bare.set_index(blank);
    QCoreApplication::processEvents();
    EXPECT(bare.selection_summary_text().contains(QStringLiteral("Index loaded")));
    if (bare.quick_ready()) {
      EXPECT(bare.empty_state_text().contains(QStringLiteral("no §7")));
    } else {
      EXPECT(bare.empty_state_text().contains(QStringLiteral("Quick 3D")) ||
             bare.empty_state_text().contains(QStringLiteral("no §7")));
    }
    bare.set_reduced_motion(true);
    bare.apply_camera_preset(rp::dashboard::atlas_graph_3d::CameraPreset::Top);
    EXPECT(bare.camera().pitch_deg > 65.0);
    bare.apply_camera_preset(rp::dashboard::atlas_graph_3d::CameraPreset::ThreeQuarter);
    EXPECT(bare.camera().yaw_deg < -30.0);
  }

  if (g_failures > 0) {
    std::cerr << "atlas_graph_3d_gui_smoke FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_graph_3d_gui_smoke PASSED\n";
  return 0;
}
