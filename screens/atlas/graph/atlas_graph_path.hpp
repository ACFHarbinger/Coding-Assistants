#pragma once

// Qt-free §7 relationship graph shortest-path finder (#313).
// Consumes AtlasIndex from /lore/index JSON only (zero markdown parsing in C++).
// Finds all shortest undirected §7 paths up to max_hops (default 3), with an
// optional decided-only filter that excludes inferred/open (dashed) edges.
// When no path exists within max_hops, reports so plainly and never infers one.

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace rp::dashboard::atlas_graph {

enum class EdgeStatus {
  Decided,
  Inferred,
  Open,
};

struct PathFindOptions {
  int max_hops = 3;
  bool decided_only = false;
  std::size_t max_paths = 16;
};

struct PathEdgeEvidence {
  std::string id;
  std::string key;
  std::string edge_from;
  std::string edge_to;
  std::string label;
  std::string lore_label;
  std::string style;  // solid | dashed | undirected | bidirectional
  EdgeStatus status = EdgeStatus::Decided;
  bool decided = true;
  rp::dashboard::atlas_shell::SourceRef source;

  // Canonical identifier matching GraphLayoutEdge (key if present, else id).
  std::string identifier() const { return !key.empty() ? key : id; }
};

struct PathStep {
  std::string from_id;
  std::string to_id;
  std::string from_display;
  std::string to_display;
  std::vector<PathEdgeEvidence> edges;
  bool all_decided = true;
};

struct GraphPath {
  std::vector<std::string> node_ids;
  std::vector<PathStep> steps;
  bool all_decided = true;
};

struct PathFindResult {
  std::string from_id;
  std::string to_id;
  std::string from_display;
  std::string to_display;
  int max_hops = 3;
  bool decided_only = false;
  bool valid_endpoints = false;
  bool found = false;
  int hop_count = -1;
  bool truncated_ties = false;
  // Informational only when decided_only==true and !found: records whether an
  // unfiltered §7 path exists within max_hops (never drawn or inferred).
  bool has_inferred_path_when_decided_only = false;
  int inferred_path_hops = -1;
  std::vector<GraphPath> paths;
  std::vector<std::string> highlighted_node_ids;
  std::vector<std::string> highlighted_edge_keys;
  std::string summary;

  bool active() const { return !from_id.empty() && !to_id.empty(); }
};

EdgeStatus classify_edge_status(const rp::dashboard::atlas_shell::AtlasGraphEdge& edge);
std::string edge_status_label(EdgeStatus status);
bool is_edge_decided(const rp::dashboard::atlas_shell::AtlasGraphEdge& edge);
std::string edge_identifier(const rp::dashboard::atlas_shell::AtlasGraphEdge& edge);
std::string graph_node_display(const rp::dashboard::atlas_shell::AtlasIndex& idx,
                               std::string_view node_id);

PathFindResult find_shortest_paths(const rp::dashboard::atlas_shell::AtlasIndex& idx,
                                   std::string_view from_id, std::string_view to_id,
                                   const PathFindOptions& opts = {});

// Parses a free-form connect prompt such as "Connect Scarlett and Thalassa" or
// "Scarlett <-> Nyxara" against graph node IDs, display names, and character/region aliases.
std::optional<std::pair<std::string, std::string>> parse_connect_query(
    const rp::dashboard::atlas_shell::AtlasIndex& idx, std::string_view raw_query);

}  // namespace rp::dashboard::atlas_graph
