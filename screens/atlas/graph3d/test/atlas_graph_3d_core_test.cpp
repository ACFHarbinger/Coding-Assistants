// Qt-free unit tests for the Lore Atlas 3D relationship graph model (#274, lane U2).
// Runs in both full Qt builds and `core-only` (Qt-free) builds.

#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_model.hpp"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

namespace {

using namespace rp::dashboard::atlas_graph_3d;
using namespace rp::dashboard::atlas_shell;

int g_failures = 0;

void check(bool cond, const char* expr, int line) {
  if (!cond) {
    std::cerr << "FAIL line " << line << ": " << expr << "\n";
    ++g_failures;
  }
}

#define EXPECT(expr) check((expr), #expr, __LINE__)

std::string read_file(const std::filesystem::path& p) {
  std::ifstream in(p);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}

std::filesystem::path find_fixture() {
  std::filesystem::path cur = std::filesystem::current_path();
  for (int i = 0; i < 8; ++i) {
    auto cand = cur / "control/test/fixtures/lore_index_v0.json";
    if (std::filesystem::exists(cand)) return cand;
    if (!cur.has_parent_path() || cur.parent_path() == cur) break;
    cur = cur.parent_path();
  }
  return {};
}

double dist3(const Vec3& a, const Vec3& b) {
  const double dx = a.x - b.x;
  const double dy = a.y - b.y;
  const double dz = a.z - b.z;
  return std::sqrt(dx * dx + dy * dy + dz * dz);
}

void test_stratified_radial_layout(const AtlasIndex& idx) {
  const Graph3DLayout layout = layout_graph_3d(idx);
  EXPECT(layout.nodes.size() == idx.graph_nodes.size());
  EXPECT(layout.edges.size() == idx.graph_edges.size());
  EXPECT(layout.nodes.size() >= 18);
  EXPECT(layout.edges.size() >= 25);

  int boss_count = 0;
  int mid_count = 0;
  int outer_count = 0;

  for (const auto& n : layout.nodes) {
    EXPECT(std::isfinite(n.position.x));
    EXPECT(std::isfinite(n.position.y));
    EXPECT(std::isfinite(n.position.z));
    EXPECT(!n.accent_hex.empty());
    EXPECT(!n.monogram.empty());

    const double r_xz = std::hypot(n.position.x, n.position.z);
    if (n.ring == RingTier::InnerBoss) {
      ++boss_count;
      EXPECT(std::abs(r_xz - layout.inner_ring_radius) < 1.0);
      EXPECT(std::abs(n.position.y) < 15.0);
    } else if (n.ring == RingTier::MidRoster) {
      ++mid_count;
      EXPECT(std::abs(r_xz - layout.mid_ring_radius) < 1.0);
    } else {
      ++outer_count;
      EXPECT(std::abs(r_xz - layout.outer_ring_radius) < 1.0);
      EXPECT(n.position.y > 40.0);
    }
  }

  EXPECT(boss_count >= 3);
  EXPECT(mid_count >= 8);
  EXPECT(outer_count >= 2);

  // Verify no two 3D nodes overlap (minimum 3D separation >= 60 world units).
  for (std::size_t i = 0; i < layout.nodes.size(); ++i) {
    for (std::size_t j = i + 1; j < layout.nodes.size(); ++j) {
      EXPECT(dist3(layout.nodes[i].position, layout.nodes[j].position) >= 60.0);
    }
  }

  // Verify specific canonical placements: Thalassa on InnerBoss, Charlotte on MidRoster.
  const int th = find_node_3d_index(layout, "thalassa");
  const int ch = find_node_3d_index(layout, "charlotte");
  EXPECT(th >= 0);
  EXPECT(ch >= 0);
  if (th >= 0) {
    EXPECT(layout.nodes[static_cast<std::size_t>(th)].ring == RingTier::InnerBoss);
    EXPECT(layout.nodes[static_cast<std::size_t>(th)].degree >= 4);
  }
  if (ch >= 0) {
    EXPECT(layout.nodes[static_cast<std::size_t>(ch)].ring == RingTier::MidRoster);
    EXPECT(layout.nodes[static_cast<std::size_t>(ch)].accent_hex == "#3e9b78");
  }
}

void test_bezier_edges_and_rule4_labels(const AtlasIndex& idx) {
  const Graph3DLayout layout = layout_graph_3d(idx);
  bool saw_stripped_mechanics = false;
  for (const auto& e : layout.edges) {
    const Vec3 s = eval_edge_3d(e, 0.0);
    const Vec3 m = eval_edge_3d(e, 0.5);
    const Vec3 end = eval_edge_3d(e, 1.0);
    EXPECT(dist3(s, e.p0) < 1e-6);
    EXPECT(dist3(end, e.p1) < 1e-6);
    // Arc midpoint arches above chord midpoint.
    const double chord_mid_y = 0.5 * (e.p0.y + e.p1.y);
    EXPECT(m.y > chord_mid_y + 10.0);

    // Rule 4: show_mechanics = false strips mechanics clauses.
    const std::string lore = edge_display_label(e, false);
    const std::string full = edge_display_label(e, true);
    EXPECT(lore == e.lore_label);
    EXPECT(full == e.label);
    if (e.mechanics && lore != full) {
      saw_stripped_mechanics = true;
    }
  }
  EXPECT(saw_stripped_mechanics);
}

void test_1hop_dimming_and_filters(const AtlasIndex& idx) {
  const Graph3DLayout layout = layout_graph_3d(idx);
  Graph3DViewState vs;

  // Unfocused baseline.
  Graph3DFilter f;
  apply_graph_3d_filter(idx, layout, f, vs);
  EXPECT(vs.visible_nodes.size() == layout.nodes.size());
  EXPECT(vs.visible_edges.size() == layout.edges.size());
  EXPECT(vs.focus_node_index == -1);
  EXPECT(std::abs(vs.background_edge_opacity - 0.62) < 1e-6);

  // Select Thalassa -> 1-hop edges bright (~0.94), non-adjacent dimmed to 0.18 (U0 spec).
  f.selected_id = "thalassa";
  apply_graph_3d_filter(idx, layout, f, vs);
  EXPECT(vs.focus_node_index >= 0);
  EXPECT(vs.incident_edge_count >= 4);
  EXPECT(std::abs(vs.background_edge_opacity - 0.18) < 1e-6);

  int bright_edges = 0;
  int dimmed_edges = 0;
  for (std::size_t ei : vs.visible_edges) {
    if (vs.edge_is_incident[ei]) {
      EXPECT(vs.edge_opacity[ei] > 0.90);
      ++bright_edges;
    } else {
      EXPECT(std::abs(vs.edge_opacity[ei] - 0.18) < 1e-6);
      ++dimmed_edges;
    }
  }
  EXPECT(bright_edges == vs.incident_edge_count);
  EXPECT(dimmed_edges > 0);

  // Undecided-only filter narrows strictly to dashed/undecided edges & incident nodes.
  Graph3DFilter uf;
  uf.undecided_only = true;
  apply_graph_3d_filter(idx, layout, uf, vs);
  EXPECT(!vs.visible_nodes.empty());
  EXPECT(vs.visible_edges.size() < layout.edges.size());
  for (std::size_t ei : vs.visible_edges) {
    EXPECT(layout.edges[ei].undecided);
  }
}

void test_orbit_camera_and_motion() {
  OrbitCamera3D cam;
  cam.reset();
  const Vec3 e0 = cam.eye_position();
  EXPECT(std::isfinite(e0.x) && std::isfinite(e0.y) && std::isfinite(e0.z));

  // Pitch clamps inside [-78, +78] so camera never flips upside-down.
  cam.orbit_by(45.0, 200.0);
  EXPECT(std::abs(cam.pitch_deg - OrbitCamera3D::kMaxPitchDeg) < 1e-6);
  cam.orbit_by(0.0, -400.0);
  EXPECT(std::abs(cam.pitch_deg - OrbitCamera3D::kMinPitchDeg) < 1e-6);

  // Zoom clamps cleanly.
  cam.zoom_by(0.001);
  EXPECT(std::abs(cam.distance - OrbitCamera3D::kMinDistance) < 1e-6);
  cam.zoom_by(1000.0);
  EXPECT(std::abs(cam.distance - OrbitCamera3D::kMaxDistance) < 1e-6);

  // Pan moves target cleanly.
  cam.reset();
  const Vec3 t0 = cam.target;
  cam.pan_by(120.0, -80.0, 720.0);
  EXPECT(dist3(cam.target, t0) > 1.0);

  // Focus & OutCubic vs reduced-motion snap.
  OrbitCamera3D dest = cam;
  dest.focus_on({100.0, 20.0, -50.0}, 320.0);
  const OrbitCamera3D mid = lerp_camera(cam, dest, 0.5, false);
  // OutCubic at t=0.5 is 1 - 0.125 = 0.875 (past linear midpoint).
  EXPECT(mid.distance < 0.5 * (cam.distance + dest.distance));
  const OrbitCamera3D snap = lerp_camera(cam, dest, 0.1, true);
  EXPECT(dist3(snap.target, dest.target) < 1e-6);
  EXPECT(std::abs(snap.distance - dest.distance) < 1e-6);
}

void test_camera_presets(const Graph3DLayout& layout) {
  EXPECT(camera_preset_label(CameraPreset::Front) == "Front");
  EXPECT(camera_preset_label(CameraPreset::ThreeQuarter) == "Three-quarter");
  EXPECT(camera_preset_label(CameraPreset::Fit) == "Fit");
  EXPECT(camera_preset_label(CameraPreset::Top) == "Top");

  const OrbitCamera3D reset = camera_for_preset(CameraPreset::Reset, layout, 16.0 / 9.0);
  EXPECT(std::abs(reset.yaw_deg + 24.0) < 1e-9);
  EXPECT(std::abs(reset.pitch_deg - 26.0) < 1e-9);
  EXPECT(std::abs(reset.distance - 860.0) < 1e-9);

  const OrbitCamera3D front = camera_for_preset(CameraPreset::Front, layout, 16.0 / 9.0);
  const OrbitCamera3D quarter = camera_for_preset(CameraPreset::ThreeQuarter, layout, 16.0 / 9.0);
  const OrbitCamera3D top = camera_for_preset(CameraPreset::Top, layout, 16.0 / 9.0);
  const OrbitCamera3D fit = camera_for_preset(CameraPreset::Fit, layout, 16.0 / 9.0);
  EXPECT(std::abs(front.yaw_deg) < 1e-9);
  EXPECT(std::abs(front.pitch_deg - 8.0) < 1e-9);
  EXPECT(quarter.yaw_deg < -30.0 && quarter.yaw_deg > -70.0);
  EXPECT(top.pitch_deg > 65.0 && top.pitch_deg <= OrbitCamera3D::kMaxPitchDeg);
  EXPECT(std::abs(fit.yaw_deg + 18.0) < 1e-9);
  EXPECT(std::abs(fit.pitch_deg - 30.0) < 1e-9);
  EXPECT(fit.distance > layout.outer_ring_radius);
  EXPECT(fit.distance <= OrbitCamera3D::kMaxDistance);
  EXPECT(std::abs(front.distance - fit.distance) < 1e-9);
  EXPECT(std::abs(top.distance - fit.distance) < 1e-9);

  const OrbitCamera3D narrow = camera_for_preset(CameraPreset::Fit, layout, 0.55);
  EXPECT(narrow.distance + 1e-6 >= fit.distance);

  Graph3DLayout empty;
  const OrbitCamera3D empty_fit = camera_for_preset(CameraPreset::Fit, empty, 1.6);
  EXPECT(std::isfinite(empty_fit.distance));
  EXPECT(empty_fit.distance >= OrbitCamera3D::kMinDistance);
  EXPECT(empty_fit.distance <= OrbitCamera3D::kMaxDistance);
}

void test_u1_portrait_contract_and_json_parse() {
  EXPECT(build_portrait_request_path("charlotte", false) ==
         "/lore/portrait/charlotte?size=thumb&safe=0");
  EXPECT(build_portrait_request_path("charlotte", true) ==
         "/lore/portrait/charlotte?size=thumb&safe=1");
  EXPECT(build_portrait_request_path("scarlett", true, "full") ==
         "/lore/portrait/scarlett?size=full&safe=1");

  EXPECT(make_monogram("Thalassa", "boss") == "TH");
  EXPECT(make_monogram("Cord-Bound Bailiff", "figure") == "CB");
  EXPECT(make_monogram("The Client", "anonymous") == "?");

  // Parse a U1-shaped JSON payload with portrait metadata verbatim.
  const std::string u1_json = R"({
    "index_version": 0,
    "characters": [
      {
        "id": "charlotte",
        "name": "Charlotte",
        "kind": "playable",
        "squad": 1,
        "confidence": "doc",
        "portrait": {
          "available": true,
          "path": "game/art/concepts/character-1/neutral-locked.jpg",
          "tier": null,
          "url_full": "/lore/portrait/charlotte?size=full&safe=0",
          "url_thumb": "/lore/portrait/charlotte?size=thumb&safe=0"
        }
      },
      {
        "id": "client",
        "name": "The Client",
        "kind": "anonymous",
        "confidence": "open",
        "portrait": {
          "available": false,
          "path": null,
          "tier": null,
          "url_full": null,
          "url_thumb": null
        }
      }
    ],
    "graph": {
      "nodes": [
        {"id": "charlotte", "display": "Charlotte", "kind": "playable"},
        {"id": "client", "display": "The Client", "kind": "anonymous"}
      ],
      "edges": [
        {"id": "e1", "from": "client", "to": "charlotte", "label": "hired", "style": "dashed"}
      ]
    }
  })";

  AtlasIndex idx;
  std::string err;
  EXPECT(parse_lore_index_json(u1_json, idx, &err));
  EXPECT(idx.index_version == 0);
  const auto* ch = find_character(idx, "charlotte");
  const auto* cl = find_character(idx, "client");
  EXPECT(ch != nullptr && ch->portrait.available);
  EXPECT(ch != nullptr && ch->portrait.path == "game/art/concepts/character-1/neutral-locked.jpg");
  EXPECT(ch != nullptr && ch->portrait.tier.empty());
  EXPECT(ch != nullptr && ch->portrait.url_thumb == "/lore/portrait/charlotte?size=thumb&safe=0");
  EXPECT(cl != nullptr && !cl->portrait.available);

  const Graph3DLayout lay = layout_graph_3d(idx);
  const int ci = find_node_3d_index(lay, "charlotte");
  const int cli = find_node_3d_index(lay, "client");
  EXPECT(ci >= 0 && lay.nodes[static_cast<std::size_t>(ci)].has_portrait);
  EXPECT(cli >= 0 && !lay.nodes[static_cast<std::size_t>(cli)].has_portrait);
  EXPECT(cli >= 0 && lay.nodes[static_cast<std::size_t>(cli)].confidence_visual ==
                         ConfidenceVisual::Open);
}

}  // namespace

int main() {
  const auto fixture = find_fixture();
  EXPECT(!fixture.empty());
  AtlasIndex idx;
  std::string err;
  EXPECT(parse_lore_index_json(read_file(fixture), idx, &err));

  test_stratified_radial_layout(idx);
  test_bezier_edges_and_rule4_labels(idx);
  test_1hop_dimming_and_filters(idx);
  test_orbit_camera_and_motion();
  test_camera_presets(layout_graph_3d(idx));
  test_u1_portrait_contract_and_json_parse();

  if (g_failures > 0) {
    std::cerr << "atlas_graph_3d_core_tests FAILED (" << g_failures << " checks)\n";
    return 1;
  }
  std::cout << "atlas_graph_3d_core_tests PASSED\n";
  return 0;
}
