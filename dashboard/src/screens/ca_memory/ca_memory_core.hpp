#pragma once

// Qt-free core of the "ca-memory" screen (lane S1): the Memory tab of the Tauri app's
// Chat & Memory view (messager/MessagerMemoryTab.tsx, MemoryLinksSection.tsx). Parses
// /ca/memory replies, builds the list, search, link and action requests, and lays out the
// graph of GET /ca/memory/graph for the QGraphicsView.

#include <string>
#include <vector>

namespace rp::dashboard::agents::memory {

// One MemoryRecord (control/src/agents/store/memories.py); search hits add `score`,
// graph nodes add `hops`.
struct Memory {
  std::string id;
  std::string scope;
  std::string workspace_path;
  std::string tier;
  std::string agent_id;
  std::string title;
  std::string body;
  std::vector<std::string> tags;
  std::string created_at;
  std::string updated_at;
  bool stale = false;
  std::string source_event_id;
  std::string tool;
  bool has_score = false;
  double score = 0.0;
  int hops = -1;
};

struct Link {
  std::string id;
  std::string from_memory_id;
  std::string to_memory_id;
  std::string relation;  // "" when the stored relation is null (plain "related")
  std::string created_by;
  std::string created_at;
};

struct Graph {
  std::string memory_id;
  int depth = 1;
  std::vector<Memory> nodes;  // the centre first
  std::vector<Link> links;
  int total_nodes = 0;
  int node_limit = 0;
  bool truncated = false;
};

enum class SearchMode { kPlain, kSemantic, kHybrid };

struct Filters {
  std::string tier;   // "" = any
  std::string scope;  // "" = any
  bool include_stale = false;
};

inline constexpr int kSearchLimit = 30;  // the React tab's hybrid limit
inline constexpr int kGraphDepthMin = 1;
inline constexpr int kGraphDepthMax = 3;

// The tiers and scopes the store accepts (memories.parse_tier / parse_scope).
std::vector<std::string> tiers();
std::vector<std::string> scopes();

bool parse_memories(const std::string& body, std::vector<Memory>& out, std::string* error = nullptr);
bool parse_memory(const std::string& body, Memory& out, std::string* error = nullptr);
bool parse_links(const std::string& body, std::vector<Link>& out, std::string* error = nullptr);
bool parse_graph(const std::string& body, Graph& out, std::string* error = nullptr);

// Request paths (query values percent-encoded; memory ids go in the path).
std::string list_path(const Filters& filters);
// Empty query: the list. Plain search ignores tier and scope on the server, so
// filter_plain applies them here, as the React tab did.
std::string search_path(SearchMode mode, const std::string& query, const Filters& filters,
                        int limit = kSearchLimit);
std::vector<Memory> filter_plain(const std::vector<Memory>& hits, const Filters& filters);
std::string links_path(const std::string& memory_id);
std::string graph_path(const std::string& memory_id, int depth);
std::string memory_path(const std::string& memory_id);  // DELETE
std::string stale_path(const std::string& memory_id);
std::string promote_path(const std::string& memory_id);
std::string unlink_path(const std::string& link_id);
int clamp_depth(int depth);

// Request bodies (compact JSON).
std::string link_body(const std::string& from_id, const std::string& to_id, const std::string& relation);
std::string stale_body(bool stale);
std::string promote_body(const std::string& to_tier);

// Display helpers.
std::string memory_label(const Memory& memory, size_t max_chars = 60);  // title, else body start
std::string tags_text(const Memory& memory);
std::string score_text(const Memory& memory);  // the raw score, 3 significant digits; "" without one
std::string relation_text(const Link& link);    // relation, else "related"
// The other end of `link` seen from `memory_id`, with an arrow for the stored direction.
std::string other_end(const Link& link, const std::string& memory_id);
std::string direction_arrow(const Link& link, const std::string& memory_id);  // "->" or "<-"
std::string graph_summary(const Graph& graph);

// ---- graph layout ------------------------------------------------------------

struct NodePlace {
  int node = 0;  // index into Graph::nodes
  double x = 0.0;
  double y = 0.0;
};

// Links between one pair of nodes, drawn as one edge.
struct EdgeGroup {
  int a = 0;  // node indices, a < b
  int b = 0;
  int count = 0;
  std::string label;  // distinct relations, comma separated
};

inline constexpr double kRingGap = 190.0;
inline constexpr double kNodeSpacing = 120.0;  // the least arc between two nodes of a ring

// Radial layout: the centre at (0, 0), each hop on its own ring, a ring's nodes ordered by the
// angle of their neighbours on the ring inside it, and rings widened to fit their nodes.
std::vector<NodePlace> layout_graph(const Graph& graph);
std::vector<EdgeGroup> group_edges(const Graph& graph);

}  // namespace rp::dashboard::agents::memory
