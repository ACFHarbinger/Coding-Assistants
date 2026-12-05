#pragma once

// Qt-free 3D relationship graph layout, 1-hop focus/dimming, orbit camera math,
// and U1 portrait URL helpers for the Lore Atlas 3D pop-out window (#274, lane U2).
//
// Roadmap rules enforced here:
//   - Rule 1: Consumes AtlasIndex from /lore/index JSON only; zero markdown in C++.
//   - Rule 3: Preserves confidence visual tier (decided / inferred / open).
//   - Rule 4: Show GDD / Mechanics defaults OFF; lore_label strips mechanics clauses.
//   - Rule 7: Portrait request paths pass safe=0|1 so the control server enforces masking.

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/graph/atlas_graph_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_graph_3d {

struct Vec3 {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
};

enum class RingTier {
  InnerBoss = 0,     // Stage Bosses (gold inner ring, Y = 0)
  MidRoster = 1,     // Playable Squad 1, Squad 2, Stage Elites (mid ring, Y ~ 0)
  OuterMystery = 2,  // Places, Factions & Mysteries (outer elevated arc, Y > 0)
};

enum class ConfidenceVisual {
  Decided = 0,   // Solid rim
  Inferred = 1,  // Dashed amber rim + "~" prefix
  Open = 2,      // Dotted slate rim + "?" indicator
};

struct Graph3DNode {
  std::string id;
  std::string display;
  std::string mermaid_id;
  std::string kind;
  std::string subgraph;
  std::string group_label;
  std::string confidence;
  RingTier ring = RingTier::OuterMystery;
  ConfidenceVisual confidence_visual = ConfidenceVisual::Decided;
  Vec3 position;
  double radius = 26.0;
  std::string accent_hex = "#8c7565";
  std::string monogram = "?";
  bool undecided = false;
  bool has_portrait = false;
  std::string portrait_path;  // Repo-relative path from U1 portrait metadata (demo fallback)
  std::string portrait_tier;  // "" = unknown (masks under safe=1), else "T0" | "T1" | "T2"
  std::string linked_region_id;
  int degree = 0;
};

struct Graph3DEdge {
  std::string id;
  std::string key;
  std::string from;
  std::string to;
  std::string label;       // Full §7 label (shown when Show GDD / Mechanics is ON)
  std::string lore_label;  // Lore-only label (shown by default, Rule 4)
  std::string style;       // solid | dashed | undirected | bidirectional
  std::size_t from_index = 0;
  std::size_t to_index = 0;
  Vec3 p0;
  Vec3 ctrl;
  Vec3 p1;
  bool mechanics = false;
  bool undecided = false;
};

struct Graph3DLayout {
  std::vector<Graph3DNode> nodes;
  std::vector<Graph3DEdge> edges;
  double inner_ring_radius = 128.0;
  double mid_ring_radius = 272.0;
  double outer_ring_radius = 408.0;
  double outer_ring_y = 74.0;
  double floor_y = -52.0;
};

struct Graph3DFilter {
  std::string query;
  bool undecided_only = false;
  bool show_mechanics = false;  // Roadmap Rule 4: defaults OFF
  std::string selected_id;
  std::string hovered_id;
};

struct Graph3DViewState {
  std::vector<std::size_t> visible_nodes;
  std::vector<std::size_t> visible_edges;
  std::vector<double> node_opacity;
  std::vector<double> edge_opacity;
  std::vector<bool> node_is_neighbor;
  std::vector<bool> edge_is_incident;
  int focus_node_index = -1;
  int incident_edge_count = 0;
  double background_edge_opacity = 0.62;
};

struct OrbitCamera3D {
  double yaw_deg = -24.0;
  double pitch_deg = 26.0;
  double distance = 860.0;
  Vec3 target{0.0, 12.0, 0.0};

  static constexpr double kMinPitchDeg = -78.0;
  static constexpr double kMaxPitchDeg = 78.0;
  static constexpr double kMinDistance = 150.0;
  static constexpr double kMaxDistance = 1550.0;

  void reset();
  void orbit_by(double delta_yaw_deg, double delta_pitch_deg);
  void pan_by(double dx_pixels, double dy_pixels, double viewport_height);
  void zoom_by(double scale_factor);
  void focus_on(const Vec3& world_pos, double focus_distance = 350.0);
  Vec3 eye_position() const;
};

// Builds a deterministic stratified radial 3D layout from AtlasIndex.
Graph3DLayout layout_graph_3d(const rp::dashboard::atlas_shell::AtlasIndex& idx);

// Evaluates a 3D quadratic Bézier edge arc at t in [0, 1].
Vec3 eval_edge_3d(const Graph3DEdge& edge, double t);

// Applies query / undecided filters and computes 1-hop neighborhood dimming
// (0.94 incident, 0.18 non-adjacent when selected or hovered).
void apply_graph_3d_filter(const rp::dashboard::atlas_shell::AtlasIndex& idx,
                           const Graph3DLayout& layout, const Graph3DFilter& filter,
                           Graph3DViewState& out);

// Returns the display label for an edge respecting Rule 4 (Show GDD / Mechanics).
std::string edge_display_label(const Graph3DEdge& edge, bool show_mechanics);

// Builds the U1 portrait HTTP request path:
//   /lore/portrait/<character_id>?size=thumb|full&safe=0|1
std::string build_portrait_request_path(std::string_view character_id, bool safe_share,
                                        std::string_view size = "thumb");

// Builds a 1-2 character monogram (or "?" for anonymous/empty nodes).
std::string make_monogram(std::string_view display, std::string_view kind);

// Finds a node index by id or mermaid_id (-1 if not found).
int find_node_3d_index(const Graph3DLayout& layout, std::string_view id);

// Smooth OutCubic interpolation between two camera states (instant snap when reduced_motion).
OrbitCamera3D lerp_camera(const OrbitCamera3D& from, const OrbitCamera3D& to, double t,
                          bool reduced_motion);

// Named orbit poses for the pop-out. Reset is the authored overview. Fit frames the
// outer ring inside a vertical field of view of 44° (the QML camera). Front, three-quarter,
// and top keep that framing distance and only change the orbit angles.
enum class CameraPreset {
  Reset = 0,
  Fit,
  Front,
  ThreeQuarter,
  Top,
};

std::string camera_preset_label(CameraPreset preset);

// `viewport_aspect` is width / height. Non-finite or tiny aspects fall back to 16:9.
OrbitCamera3D camera_for_preset(CameraPreset preset, const Graph3DLayout& layout,
                                double viewport_aspect = 16.0 / 9.0);

}  // namespace rp::dashboard::atlas_graph_3d
