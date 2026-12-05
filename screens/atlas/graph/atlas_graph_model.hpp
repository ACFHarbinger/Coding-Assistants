#pragma once

// Qt-free §7 relationship graph layout + filters for the Lore Atlas (#265, lane D).
// Consumes AtlasIndex from /lore/index JSON only (Roadmap Rule 1: no markdown in C++).

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_graph {

struct GraphLayoutNode {
  std::string id;
  std::string display;
  std::string mermaid_id;
  std::string kind;
  std::string subgraph;
  std::string column_id;
  std::string column_label;
  int column = 0;
  int row = 0;
  double x = 0.0;  // centre, world units
  double y = 0.0;
  double w = 168.0;
  double h = 42.0;
  bool undecided = false;
};

struct GraphLayoutEdge {
  std::string id;
  std::string key;
  std::string from;
  std::string to;
  std::string label;       // full §7 label (shown with Show GDD / Mechanics on)
  std::string lore_label;  // label minus mechanics clauses (default view, Rule 4)
  std::string style;  // solid | dashed | undirected | bidirectional
  double x0 = 0.0;
  double y0 = 0.0;
  double x1 = 0.0;
  double y1 = 0.0;
  bool mechanics = false;
  bool undecided = false;
};

struct GraphColumn {
  std::string id;
  std::string label;
  double x = 0.0;
  double y = 0.0;
  double w = 0.0;
  double h = 0.0;
};

struct GraphLayout {
  std::vector<GraphLayoutNode> nodes;
  std::vector<GraphLayoutEdge> edges;
  std::vector<GraphColumn> columns;
  double width = 0.0;
  double height = 0.0;
};

struct GraphFilter {
  std::string query;  // already lowercased, may be empty
  bool undecided_only = false;
  bool show_mechanics = false;  // Roadmap Rule 4: default OFF
};

struct GraphView {
  std::vector<std::size_t> visible_nodes;
  std::vector<std::size_t> visible_edges;
};

// A placed edge label in world units (centre x/y, width/height), already elided.
struct EdgeLabelPlacement {
  std::size_t edge = 0;
  std::string text;
  double x = 0.0;
  double y = 0.0;
  double w = 0.0;
  double h = 0.0;
  bool full = false;  // a priority (selected / hovered) label, placed first and not elided
};

struct LabelMetrics {
  double char_w = 5.8;   // world units per character (approximate, matches the 8.5 pt label font)
  double line_h = 15.0;  // world units per label line
  double max_w = 130.0;  // longest label box; longer text is elided with "…"
  double pad = 3.0;      // clearance from nodes and other labels
};

GraphLayout layout_graph(const rp::dashboard::atlas_shell::AtlasIndex& idx);

// Point on edge e's drawn curve (cubic: horizontal tangents at both ends), t in [0, 1].
void edge_curve_point(const GraphLayoutEdge& e, double t, double& x, double& y);

// Places labels for visible edges so no label box overlaps a visible node or another label.
// Text is the lore label unless show_mechanics; edges whose label is empty or finds no free
// spot get no placement (the widget still shows them on hover / selection).
std::vector<EdgeLabelPlacement> place_edge_labels(const GraphLayout& layout, const GraphView& view,
                                                  bool show_mechanics,
                                                  const LabelMetrics& metrics = {},
                                                  const std::vector<std::size_t>& priority = {});

void apply_graph_filter(const rp::dashboard::atlas_shell::AtlasIndex& idx,
                        const GraphLayout& layout, const GraphFilter& filter, GraphView& out);

const GraphLayoutNode* find_layout_node(const GraphLayout& layout, std::string_view id);

int hit_test_node(const GraphLayout& layout, const GraphView& view, double world_x,
                  double world_y);
int hit_test_edge(const GraphLayout& layout, const GraphView& view, double world_x,
                  double world_y, double max_dist = 8.0);

std::string normalize_query(std::string_view raw);

// Zoom clamps shared by the widget and the fit helper.
inline constexpr double kGraphMinZoom = 0.35;
inline constexpr double kGraphMaxZoom = 2.8;

// Pan/zoom that frames a layout inside a canvas. `applied` is false when the
// layout or canvas is too small to fit (the caller keeps the current view).
struct GraphCanvasFit {
  double zoom = 1.0;
  double pan_x = 0.0;
  double pan_y = 0.0;
  bool applied = false;
};

GraphCanvasFit fit_graph_canvas(double layout_w, double layout_h, double canvas_left,
                                double canvas_top, double canvas_w, double canvas_h,
                                double min_zoom = kGraphMinZoom,
                                double max_zoom = kGraphMaxZoom);

// Locale-independent zoom readout, always one decimal and a dot: "1.4x".
std::string format_zoom_readout(double zoom);

}  // namespace rp::dashboard::atlas_graph
