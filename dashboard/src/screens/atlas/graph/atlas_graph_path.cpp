#include "atlas_graph_path.hpp"

#include <algorithm>
#include <cctype>
#include <map>
#include <set>
#include <unordered_map>
#include <unordered_set>

namespace rp::dashboard::atlas_graph {
namespace {

using rp::dashboard::atlas_shell::AtlasCharacter;
using rp::dashboard::atlas_shell::AtlasFaction;
using rp::dashboard::atlas_shell::AtlasGraphEdge;
using rp::dashboard::atlas_shell::AtlasGraphNode;
using rp::dashboard::atlas_shell::AtlasIndex;
using rp::dashboard::atlas_shell::AtlasRegion;
using rp::dashboard::atlas_shell::find_character;
using rp::dashboard::atlas_shell::find_faction;
using rp::dashboard::atlas_shell::find_region;
using rp::dashboard::atlas_shell::lore_label;

std::string to_lower(std::string_view text) {
  std::string out(text);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

std::string trim(std::string_view text) {
  std::size_t a = 0;
  std::size_t b = text.size();
  while (a < b && std::isspace(static_cast<unsigned char>(text[a]))) ++a;
  while (b > a && std::isspace(static_cast<unsigned char>(text[b - 1]))) --b;
  return std::string(text.substr(a, b - a));
}

bool contains_ci(std::string_view hay, std::string_view needle) {
  return to_lower(hay).find(to_lower(needle)) != std::string::npos;
}

std::string display_for_node(const AtlasIndex& idx, const AtlasGraphNode& node) {
  if (const AtlasCharacter* ch = find_character(idx, node.id)) {
    if (!ch->name.empty()) return ch->name;
  }
  if (const AtlasFaction* f = find_faction(idx, node.id)) {
    if (!f->name.empty()) return f->name;
  }
  if (const AtlasRegion* r = find_region(idx, node.id)) {
    if (!r->title.empty()) return r->title;
  }
  if (!node.display.empty()) return node.display;
  return node.id;
}

PathEdgeEvidence make_evidence(const AtlasGraphEdge& edge) {
  PathEdgeEvidence ev;
  ev.id = edge.id;
  ev.key = edge.key;
  ev.edge_from = edge.from;
  ev.edge_to = edge.to;
  ev.label = edge.label;
  ev.lore_label = lore_label(edge.label);
  ev.style = edge.style.empty() ? std::string("solid") : edge.style;
  ev.status = classify_edge_status(edge);
  ev.decided = (ev.status == EdgeStatus::Decided);
  ev.source = edge.source;
  return ev;
}

std::string format_hops(int hops) {
  return std::to_string(hops) + (hops == 1 ? " hop" : " hops");
}

std::string resolve_entity_token(const AtlasIndex& idx, std::string_view token) {
  const std::string q = to_lower(trim(token));
  if (q.empty()) return {};

  // Pass 1: exact match on node id, display name, mermaid_id, or entity aliases.
  for (const auto& node : idx.graph_nodes) {
    if (to_lower(node.id) == q || to_lower(node.display) == q ||
        to_lower(node.mermaid_id) == q || to_lower(display_for_node(idx, node)) == q) {
      return node.id;
    }
    if (const AtlasCharacter* ch = find_character(idx, node.id)) {
      for (const auto& alias : ch->aliases) {
        if (to_lower(alias) == q) return node.id;
      }
    }
    if (const AtlasRegion* r = find_region(idx, node.id)) {
      for (const auto& alias : r->aliases) {
        if (to_lower(alias) == q) return node.id;
      }
    }
  }

  // Pass 2: unique prefix or substring match on display name or id.
  std::string unique_match;
  int matches = 0;
  for (const auto& node : idx.graph_nodes) {
    const std::string disp = to_lower(display_for_node(idx, node));
    const std::string id_l = to_lower(node.id);
    if (disp.find(q) != std::string::npos || id_l.find(q) != std::string::npos) {
      unique_match = node.id;
      ++matches;
    }
  }
  return matches == 1 ? unique_match : std::string{};
}

}  // namespace

EdgeStatus classify_edge_status(const AtlasGraphEdge& edge) {
  if (to_lower(edge.style) == "dashed") {
    if (contains_ci(edge.label, "no decided") || contains_ci(edge.label, "withheld") ||
        contains_ci(edge.label, "open") || contains_ci(edge.label, "tbd") ||
        contains_ci(edge.label, "unknown") || edge.label.find('?') != std::string::npos) {
      return EdgeStatus::Open;
    }
    return EdgeStatus::Inferred;
  }
  return EdgeStatus::Decided;
}

std::string edge_status_label(EdgeStatus status) {
  switch (status) {
    case EdgeStatus::Decided:
      return "decided";
    case EdgeStatus::Inferred:
      return "inferred";
    case EdgeStatus::Open:
      return "open";
  }
  return "decided";
}

bool is_edge_decided(const AtlasGraphEdge& edge) {
  return classify_edge_status(edge) == EdgeStatus::Decided;
}

std::string edge_identifier(const AtlasGraphEdge& edge) {
  return !edge.key.empty() ? edge.key : edge.id;
}

std::string graph_node_display(const AtlasIndex& idx, std::string_view node_id) {
  for (const auto& node : idx.graph_nodes) {
    if (node.id == node_id) return display_for_node(idx, node);
  }
  return std::string(node_id);
}

PathFindResult find_shortest_paths(const AtlasIndex& idx, std::string_view from_id,
                                   std::string_view to_id, const PathFindOptions& opts) {
  PathFindResult result;
  result.from_id = std::string(from_id);
  result.to_id = std::string(to_id);
  result.max_hops = std::clamp(opts.max_hops, 0, 12);
  result.decided_only = opts.decided_only;
  const std::size_t max_paths = std::max<std::size_t>(1, opts.max_paths);

  std::unordered_map<std::string, std::string> displays;
  displays.reserve(idx.graph_nodes.size());
  for (const auto& node : idx.graph_nodes) {
    displays.emplace(node.id, display_for_node(idx, node));
  }

  const auto from_it = displays.find(result.from_id);
  const auto to_it = displays.find(result.to_id);
  result.from_display = (from_it != displays.end()) ? from_it->second : result.from_id;
  result.to_display = (to_it != displays.end()) ? to_it->second : result.to_id;

  if (from_it == displays.end() || to_it == displays.end()) {
    result.valid_endpoints = false;
    result.found = false;
    if (from_it == displays.end() && to_it == displays.end()) {
      result.summary = "Neither '" + result.from_id + "' nor '" + result.to_id +
                       "' is in the §7 relationship graph.";
    } else if (from_it == displays.end()) {
      result.summary = "'" + result.from_id + "' is not in the §7 relationship graph.";
    } else {
      result.summary = "'" + result.to_id + "' is not in the §7 relationship graph.";
    }
    return result;
  }

  result.valid_endpoints = true;

  if (result.from_id == result.to_id) {
    result.found = true;
    result.hop_count = 0;
    GraphPath trivial;
    trivial.node_ids.push_back(result.from_id);
    trivial.all_decided = true;
    result.paths.push_back(std::move(trivial));
    result.highlighted_node_ids.push_back(result.from_id);
    result.summary = result.from_display + " is the same entity (0 hops).";
    return result;
  }

  // Build deterministic undirected adjacency: adj[u][v] -> eligible §7 edges between u and v.
  using EdgeList = std::vector<const AtlasGraphEdge*>;
  std::map<std::string, std::map<std::string, EdgeList>> adj;
  for (const auto& edge : idx.graph_edges) {
    if (edge.from == edge.to) continue;
    if (displays.find(edge.from) == displays.end() || displays.find(edge.to) == displays.end()) {
      continue;
    }
    if (result.decided_only && !is_edge_decided(edge)) continue;
    adj[edge.from][edge.to].push_back(&edge);
    adj[edge.to][edge.from].push_back(&edge);
  }
  for (auto& [u, nbrs] : adj) {
    for (auto& [v, elist] : nbrs) {
      std::sort(elist.begin(), elist.end(), [](const AtlasGraphEdge* a, const AtlasGraphEdge* b) {
        if (a->id != b->id) return a->id < b->id;
        if (a->key != b->key) return a->key < b->key;
        if (a->from != b->from) return a->from < b->from;
        return a->to < b->to;
      });
    }
  }

  // Level-by-level BFS up to result.max_hops, recording all shortest-path predecessors.
  std::unordered_map<std::string, int> dist;
  std::unordered_map<std::string, std::vector<std::string>> parents;
  dist[result.from_id] = 0;
  std::vector<std::string> frontier = {result.from_id};

  for (int depth = 0; depth < result.max_hops && !frontier.empty(); ++depth) {
    if (dist.find(result.to_id) != dist.end()) break;
    std::vector<std::string> next_frontier;
    std::unordered_set<std::string> next_seen;
    for (const auto& u : frontier) {
      const auto adj_it = adj.find(u);
      if (adj_it == adj.end()) continue;
      for (const auto& [v, _edges] : adj_it->second) {
        const auto d_it = dist.find(v);
        if (d_it == dist.end()) {
          dist[v] = depth + 1;
          parents[v].push_back(u);
          if (next_seen.insert(v).second) next_frontier.push_back(v);
        } else if (d_it->second == depth + 1) {
          parents[v].push_back(u);
        }
      }
    }
    std::sort(next_frontier.begin(), next_frontier.end());
    frontier = std::move(next_frontier);
  }

  const auto target_it = dist.find(result.to_id);
  if (target_it == dist.end()) {
    result.found = false;
    result.hop_count = -1;
    // Highlight selected endpoints only (no edges — never invent a path).
    result.highlighted_node_ids = {result.from_id, result.to_id};
    std::sort(result.highlighted_node_ids.begin(), result.highlighted_node_ids.end());

    if (result.decided_only) {
      PathFindOptions probe_opts;
      probe_opts.max_hops = result.max_hops;
      probe_opts.decided_only = false;
      probe_opts.max_paths = 1;
      const PathFindResult probe = find_shortest_paths(idx, from_id, to_id, probe_opts);
      if (probe.found) {
        result.has_inferred_path_when_decided_only = true;
        result.inferred_path_hops = probe.hop_count;
      }
    }

    if (result.decided_only && result.has_inferred_path_when_decided_only) {
      result.summary = "No decided-only §7 path between " + result.from_display + " and " +
                       result.to_display + " within " + format_hops(result.max_hops) +
                       " (a " + std::to_string(result.inferred_path_hops) +
                       "-hop path exists using inferred/open edges).";
    } else if (result.decided_only) {
      result.summary = "No decided-only §7 path between " + result.from_display + " and " +
                       result.to_display + " within " + format_hops(result.max_hops) + ".";
    } else {
      result.summary = "No §7 path between " + result.from_display + " and " + result.to_display +
                       " within " + format_hops(result.max_hops) + ".";
    }
    return result;
  }

  // Reconstruct all shortest simple node-paths from to_id back to from_id.
  for (auto& [node, plist] : parents) {
    std::sort(plist.begin(), plist.end());
    plist.erase(std::unique(plist.begin(), plist.end()), plist.end());
  }

  std::vector<std::vector<std::string>> raw_chains;
  std::vector<std::string> stack = {result.to_id};
  auto dfs = [&](auto&& self, const std::string& cur) -> void {
    if (cur == result.from_id) {
      if (raw_chains.size() >= max_paths) {
        result.truncated_ties = true;
        return;
      }
      std::vector<std::string> chain(stack.rbegin(), stack.rend());
      raw_chains.push_back(std::move(chain));
      return;
    }
    const auto p_it = parents.find(cur);
    if (p_it == parents.end()) return;
    for (const auto& prev : p_it->second) {
      if (result.truncated_ties) return;
      stack.push_back(prev);
      self(self, prev);
      stack.pop_back();
    }
  };
  dfs(dfs, result.to_id);

  std::set<std::string> hi_nodes;
  std::set<std::string> hi_edges;

  result.found = true;
  result.hop_count = target_it->second;
  result.paths.reserve(raw_chains.size());

  for (auto& chain : raw_chains) {
    GraphPath gp;
    gp.node_ids = chain;
    gp.all_decided = true;
    for (const auto& nid : chain) hi_nodes.insert(nid);

    for (std::size_t i = 0; i + 1 < chain.size(); ++i) {
      PathStep step;
      step.from_id = chain[i];
      step.to_id = chain[i + 1];
      step.from_display = displays[step.from_id];
      step.to_display = displays[step.to_id];
      step.all_decided = true;

      const auto& elist = adj[step.from_id][step.to_id];
      step.edges.reserve(elist.size());
      for (const AtlasGraphEdge* edge : elist) {
        PathEdgeEvidence ev = make_evidence(*edge);
        if (!ev.decided) {
          step.all_decided = false;
          gp.all_decided = false;
        }
        hi_edges.insert(ev.identifier());
        step.edges.push_back(std::move(ev));
      }
      gp.steps.push_back(std::move(step));
    }
    result.paths.push_back(std::move(gp));
  }

  std::sort(result.paths.begin(), result.paths.end(), [](const GraphPath& a, const GraphPath& b) {
    if (a.all_decided != b.all_decided) return a.all_decided > b.all_decided;
    return a.node_ids < b.node_ids;
  });

  result.highlighted_node_ids.assign(hi_nodes.begin(), hi_nodes.end());
  result.highlighted_edge_keys.assign(hi_edges.begin(), hi_edges.end());

  const std::size_t n = result.paths.size();
  std::string path_word = (n == 1) ? "1 shortest §7 path" : (std::to_string(n) + " tied shortest §7 paths");
  if (result.truncated_ties) path_word += "+";
  result.summary = result.from_display + " ↔ " + result.to_display + " · " +
                   format_hops(result.hop_count) + " (" + path_word +
                   (result.decided_only ? ", decided only)" : ")");
  return result;
}

std::optional<std::pair<std::string, std::string>> parse_connect_query(
    const AtlasIndex& idx, std::string_view raw_query) {
  std::string s = trim(raw_query);
  if (s.empty()) return std::nullopt;

  const std::string lower = to_lower(s);
  if (lower.rfind("connect ", 0) == 0) {
    s = trim(s.substr(8));
  } else if (lower.rfind("path ", 0) == 0) {
    s = trim(s.substr(5));
  }

  const std::vector<std::string> seps = {" <-> ", " ↔ ", " -> ", " to ", " and ", " & ", " / "};
  const std::string s_lower = to_lower(s);
  for (const auto& sep : seps) {
    const std::size_t pos = s_lower.find(sep);
    if (pos == std::string::npos) continue;
    const std::string lhs = trim(s.substr(0, pos));
    const std::string rhs = trim(s.substr(pos + sep.size()));
    const std::string a = resolve_entity_token(idx, lhs);
    const std::string b = resolve_entity_token(idx, rhs);
    if (!a.empty() && !b.empty()) {
      return std::make_pair(a, b);
    }
  }
  return std::nullopt;
}

}  // namespace rp::dashboard::atlas_graph
