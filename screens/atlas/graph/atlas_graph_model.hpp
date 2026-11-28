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
  std::string label;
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

GraphLayout layout_graph(const rp::dashboard::atlas_shell::AtlasIndex& idx);

void apply_graph_filter(const rp::dashboard::atlas_shell::AtlasIndex& idx,
                        const GraphLayout& layout, const GraphFilter& filter, GraphView& out);

const GraphLayoutNode* find_layout_node(const GraphLayout& layout, std::string_view id);

int hit_test_node(const GraphLayout& layout, const GraphView& view, double world_x,
                  double world_y);
int hit_test_edge(const GraphLayout& layout, const GraphView& view, double world_x,
                  double world_y, double max_dist = 8.0);

std::string normalize_query(std::string_view raw);

}  // namespace rp::dashboard::atlas_graph
