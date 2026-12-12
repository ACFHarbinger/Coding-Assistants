#include "ca_memory_core.hpp"

#include <algorithm>
#include <cmath>
#include <charconv>
#include <map>
#include <set>

#include "core/json/json_util.hpp"

namespace rp::dashboard::agents::memory {

namespace ju = rp::dashboard::json_util;

namespace {

constexpr double kPi = 3.14159265358979323846;

std::string field(const ju::JsonValue& object, const char* key) {
  const ju::JsonValue* value = object.find(key);
  return value && value->is_string() ? value->as_string() : std::string();
}

bool parse_root(const std::string& body, ju::JsonValue& root, std::string* error) {
  std::string parse_error;
  if (!ju::json_parse(body, root, &parse_error)) {
    if (error) *error = "reply is not JSON: " + parse_error;
    return false;
  }
  return true;
}

std::vector<std::string> parse_tags(const std::string& tags_json) {
  std::vector<std::string> tags;
  ju::JsonValue value;
  if (!ju::json_parse(tags_json, value) || !value.is_array()) return tags;
  for (const ju::JsonValue& tag : *value.as_array()) {
    if (tag.is_string()) tags.push_back(tag.as_string());
  }
  return tags;
}

Memory memory_from(const ju::JsonValue& item) {
  Memory m;
  m.id = field(item, "id");
  m.scope = field(item, "scope");
  m.workspace_path = field(item, "workspace_path");
  m.tier = field(item, "tier");
  m.agent_id = field(item, "agent_id");
  m.title = field(item, "title");
  m.body = field(item, "body");
  m.tags = parse_tags(field(item, "tags_json"));
  m.created_at = field(item, "created_at");
  m.updated_at = field(item, "updated_at");
  if (const ju::JsonValue* stale = item.find("stale"); stale && stale->is_bool()) m.stale = stale->as_bool();
  m.source_event_id = field(item, "source_event_id");
  m.tool = field(item, "tool");
  if (const ju::JsonValue* score = item.find("score"); score && score->is_number()) {
    m.has_score = true;
    m.score = score->as_double();
  }
  if (const ju::JsonValue* hops = item.find("hops"); hops && hops->is_number()) {
    m.hops = static_cast<int>(hops->as_int(static_cast<int64_t>(hops->as_double())));
  }
  return m;
}

Link link_from(const ju::JsonValue& item) {
  return {field(item, "id"), field(item, "from_memory_id"), field(item, "to_memory_id"),
          field(item, "relation"), field(item, "created_by"), field(item, "created_at")};
}

int int_field(const ju::JsonValue& object, const char* key, int fallback) {
  const ju::JsonValue* value = object.find(key);
  if (!value || !value->is_number()) return fallback;
  return static_cast<int>(value->as_int(static_cast<int64_t>(value->as_double())));
}

std::string enc(const std::string& text) { return ju::url_encode(text); }

std::string json_text(const std::string& text) { return ju::json_stringify(ju::JsonValue(text)); }

// Cuts `text` to at most `max_chars` code points, never inside a UTF-8 sequence.
std::string cut(const std::string& text, size_t max_chars) {
  size_t chars = 0;
  for (size_t i = 0; i < text.size(); ++i) {
    if ((static_cast<unsigned char>(text[i]) & 0xC0) == 0x80) continue;
    if (chars == max_chars) return text.substr(0, i) + "...";
    ++chars;
  }
  return text;
}

}  // namespace

std::vector<std::string> tiers() { return {"short_term", "episodic", "semantic"}; }
std::vector<std::string> scopes() { return {"global", "workspace"}; }

bool parse_memories(const std::string& body, std::vector<Memory>& out, std::string* error) {
  out.clear();
  ju::JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_array()) {
    if (error) *error = "reply is not a JSON array";
    return false;
  }
  for (const ju::JsonValue& item : *root.as_array()) {
    if (item.is_object() && !field(item, "id").empty()) out.push_back(memory_from(item));
  }
  return true;
}

bool parse_memory(const std::string& body, Memory& out, std::string* error) {
  ju::JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_object()) {
    if (error) *error = "reply is not a JSON object";
    return false;
  }
  out = memory_from(root);
  return true;
}

bool parse_links(const std::string& body, std::vector<Link>& out, std::string* error) {
  out.clear();
  ju::JsonValue root;
  if (!parse_root(body, root, error)) return false;
  if (!root.is_array()) {
    if (error) *error = "reply is not a JSON array";
    return false;
  }
  for (const ju::JsonValue& item : *root.as_array()) {
    if (item.is_object()) out.push_back(link_from(item));
  }
  return true;
}

bool parse_graph(const std::string& body, Graph& out, std::string* error) {
  out = Graph{};
  ju::JsonValue root;
  if (!parse_root(body, root, error)) return false;
  const ju::JsonValue* nodes = root.find("nodes");
  const ju::JsonValue* links = root.find("links");
  if (!root.is_object() || !nodes || !nodes->is_array() || !links || !links->is_array()) {
    if (error) *error = "reply is not a memory graph";
    return false;
  }
  out.memory_id = field(root, "memory_id");
  out.depth = int_field(root, "depth", 1);
  for (const ju::JsonValue& item : *nodes->as_array()) {
    if (item.is_object()) out.nodes.push_back(memory_from(item));
  }
  for (const ju::JsonValue& item : *links->as_array()) {
    if (item.is_object()) out.links.push_back(link_from(item));
  }
  out.total_nodes = int_field(root, "total_nodes", static_cast<int>(out.nodes.size()));
  out.node_limit = int_field(root, "node_limit", 0);
  if (const ju::JsonValue* truncated = root.find("truncated"); truncated && truncated->is_bool()) {
    out.truncated = truncated->as_bool();
  }
  return true;
}

std::string list_path(const Filters& filters) {
  std::string path = "/ca/memory";
  std::string sep = "?";
  if (!filters.scope.empty()) {
    path += sep + "scope=" + enc(filters.scope);
    sep = "&";
  }
  if (!filters.tier.empty()) {
    path += sep + "tier=" + enc(filters.tier);
    sep = "&";
  }
  if (filters.include_stale) path += sep + "include_stale=true";
  return path;
}

std::string search_path(SearchMode mode, const std::string& query, const Filters& filters, int limit) {
  if (query.empty()) return list_path(filters);
  if (mode == SearchMode::kPlain) return "/ca/memory/search?query=" + enc(query);
  std::string path = mode == SearchMode::kSemantic ? "/ca/memory/search/semantic" : "/ca/memory/search/hybrid";
  path += "?query=" + enc(query) + "&limit=" + std::to_string(limit);
  if (!filters.scope.empty()) path += "&scope=" + enc(filters.scope);
  if (!filters.tier.empty()) path += "&tier=" + enc(filters.tier);
  return path;
}

std::vector<Memory> filter_plain(const std::vector<Memory>& hits, const Filters& filters) {
  std::vector<Memory> out;
  for (const Memory& m : hits) {
    if (!filters.tier.empty() && m.tier != filters.tier) continue;
    if (!filters.scope.empty() && m.scope != filters.scope) continue;
    out.push_back(m);
  }
  return out;
}

std::string links_path(const std::string& memory_id) { return "/ca/memory/" + enc(memory_id) + "/links"; }

int clamp_depth(int depth) { return std::clamp(depth, kGraphDepthMin, kGraphDepthMax); }

std::string graph_path(const std::string& memory_id, int depth) {
  return "/ca/memory/graph?memory_id=" + enc(memory_id) + "&depth=" + std::to_string(clamp_depth(depth));
}

std::string memory_path(const std::string& memory_id) { return "/ca/memory/" + enc(memory_id); }
std::string stale_path(const std::string& memory_id) { return memory_path(memory_id) + "/stale"; }
std::string promote_path(const std::string& memory_id) { return memory_path(memory_id) + "/promote"; }
std::string unlink_path(const std::string& link_id) { return "/ca/memory/links/" + enc(link_id); }

std::string link_body(const std::string& from_id, const std::string& to_id, const std::string& relation) {
  return "{\"from_memory_id\":" + json_text(from_id) + ",\"to_memory_id\":" + json_text(to_id) +
         ",\"relation\":" + (relation.empty() ? std::string("null") : json_text(relation)) +
         ",\"created_by\":\"human\"}";
}

std::string stale_body(bool stale) { return stale ? "{\"stale\":true}" : "{\"stale\":false}"; }

std::string promote_body(const std::string& to_tier) { return "{\"to_tier\":" + json_text(to_tier) + "}"; }

std::string memory_label(const Memory& memory, size_t max_chars) {
  std::string text = memory.title;
  if (text.empty()) {
    text = memory.body.substr(0, memory.body.find('\n'));
  }
  if (text.empty()) text = memory.id.substr(0, 8);
  return cut(text, max_chars);
}

std::string tags_text(const Memory& memory) {
  std::string out;
  for (const std::string& tag : memory.tags) {
    if (!out.empty()) out += ", ";
    out += tag;
  }
  return out;
}

std::string score_text(const Memory& memory) {
  if (!memory.has_score) return {};
  // std::to_chars ignores LC_NUMERIC (QApplication sets the user's locale; printf would not).
  char text[32];
  const auto done = std::to_chars(text, text + sizeof text, memory.score, std::chars_format::general, 3);
  return std::string(text, done.ptr);
}

std::string relation_text(const Link& link) { return link.relation.empty() ? "related" : link.relation; }

std::string other_end(const Link& link, const std::string& memory_id) {
  return link.from_memory_id == memory_id ? link.to_memory_id : link.from_memory_id;
}

std::string direction_arrow(const Link& link, const std::string& memory_id) {
  return link.from_memory_id == memory_id ? "->" : "<-";
}

std::string graph_summary(const Graph& graph) {
  std::string text = std::to_string(graph.nodes.size()) + " memories, " +
                     std::to_string(graph.links.size()) + " links, depth " + std::to_string(graph.depth);
  if (graph.truncated) {
    text += "; showing the nearest " + std::to_string(graph.nodes.size()) + " of " +
            std::to_string(graph.total_nodes) + " (server limit " + std::to_string(graph.node_limit) + ")";
  }
  return text;
}

std::vector<NodePlace> layout_graph(const Graph& graph) {
  const int n = static_cast<int>(graph.nodes.size());
  std::vector<NodePlace> places(static_cast<size_t>(n));
  if (n == 0) return places;
  std::map<std::string, int> index;
  for (int i = 0; i < n; ++i) index[graph.nodes[static_cast<size_t>(i)].id] = i;
  std::vector<std::set<int>> neighbours(static_cast<size_t>(n));
  for (const Link& link : graph.links) {
    const auto a = index.find(link.from_memory_id);
    const auto b = index.find(link.to_memory_id);
    if (a == index.end() || b == index.end() || a->second == b->second) continue;
    neighbours[static_cast<size_t>(a->second)].insert(b->second);
    neighbours[static_cast<size_t>(b->second)].insert(a->second);
  }

  // Rings by hops; the centre (index 0) is ring 0 whatever its hops say.
  std::map<int, std::vector<int>> rings;
  for (int i = 1; i < n; ++i) {
    const int hops = graph.nodes[static_cast<size_t>(i)].hops;
    rings[hops < 1 ? 1 : hops].push_back(i);
  }
  std::vector<double> angle(static_cast<size_t>(n), 0.0);
  std::vector<bool> placed(static_cast<size_t>(n), false);
  places[0] = {0, 0.0, 0.0};
  placed[0] = true;
  double radius = 0.0;
  for (auto& [ring, members] : rings) {
    // Order by the mean angle of already placed neighbours; keep reply order otherwise.
    std::vector<std::pair<double, int>> keyed;
    for (size_t k = 0; k < members.size(); ++k) {
      const int node = members[k];
      double sum = 0.0;
      int count = 0;
      for (int other : neighbours[static_cast<size_t>(node)]) {
        if (placed[static_cast<size_t>(other)] && other != 0) {
          sum += angle[static_cast<size_t>(other)];
          ++count;
        }
      }
      keyed.emplace_back(count ? sum / count : 10.0 + static_cast<double>(k), node);
    }
    std::stable_sort(keyed.begin(), keyed.end(),
                     [](const auto& x, const auto& y) { return x.first < y.first; });
    const double count = static_cast<double>(keyed.size());
    radius = std::max(radius + kRingGap, count * kNodeSpacing / (2.0 * kPi));
    const double offset = -kPi / 2.0 + (ring % 2 == 0 ? kPi / std::max(count, 1.0) : 0.0);
    for (size_t k = 0; k < keyed.size(); ++k) {
      const int node = keyed[k].second;
      const double a = offset + 2.0 * kPi * static_cast<double>(k) / count;
      angle[static_cast<size_t>(node)] = a;
      places[static_cast<size_t>(node)] = {node, radius * std::cos(a), radius * std::sin(a)};
    }
    for (const auto& entry : keyed) placed[static_cast<size_t>(entry.second)] = true;
  }
  return places;
}

std::vector<EdgeGroup> group_edges(const Graph& graph) {
  std::map<std::string, int> index;
  for (size_t i = 0; i < graph.nodes.size(); ++i) index[graph.nodes[i].id] = static_cast<int>(i);
  std::map<std::pair<int, int>, size_t> by_pair;
  std::vector<EdgeGroup> groups;
  std::vector<std::vector<std::string>> relations;
  for (const Link& link : graph.links) {
    const auto a = index.find(link.from_memory_id);
    const auto b = index.find(link.to_memory_id);
    if (a == index.end() || b == index.end() || a->second == b->second) continue;
    const std::pair<int, int> key{std::min(a->second, b->second), std::max(a->second, b->second)};
    auto it = by_pair.find(key);
    if (it == by_pair.end()) {
      it = by_pair.emplace(key, groups.size()).first;
      groups.push_back({key.first, key.second, 0, ""});
      relations.emplace_back();
    }
    groups[it->second].count += 1;
    const std::string rel = relation_text(link);
    auto& seen = relations[it->second];
    if (std::find(seen.begin(), seen.end(), rel) == seen.end()) seen.push_back(rel);
  }
  for (size_t i = 0; i < groups.size(); ++i) {
    for (const std::string& rel : relations[i]) {
      if (!groups[i].label.empty()) groups[i].label += ", ";
      groups[i].label += rel;
    }
    if (groups[i].count > 1) groups[i].label += " (x" + std::to_string(groups[i].count) + ")";
  }
  return groups;
}

}  // namespace rp::dashboard::agents::memory
