#include "atlas_graph_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <unordered_map>
#include <unordered_set>

namespace rp::dashboard::atlas_graph {
namespace {

using rp::dashboard::atlas_shell::AtlasCharacter;
using rp::dashboard::atlas_shell::AtlasFaction;
using rp::dashboard::atlas_shell::AtlasGraphNode;
using rp::dashboard::atlas_shell::AtlasIndex;
using rp::dashboard::atlas_shell::AtlasRegion;
using rp::dashboard::atlas_shell::find_character;
using rp::dashboard::atlas_shell::find_faction;
using rp::dashboard::atlas_shell::find_region;
using rp::dashboard::atlas_shell::is_character_undecided;
using rp::dashboard::atlas_shell::is_mechanics_text;
using rp::dashboard::atlas_shell::lore_label;
using rp::dashboard::atlas_shell::is_region_undecided;

constexpr double kNodeW = 168.0;
constexpr double kNodeH = 42.0;
constexpr double kColGap = 160.0;  // room for edge labels between columns
constexpr double kRowGap = 30.0;
constexpr double kPadX = 48.0;
constexpr double kPadY = 64.0;
constexpr double kHeaderH = 28.0;

std::string to_lower(std::string_view text) {
  std::string out(text);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

bool contains_ci(std::string_view hay, std::string_view needle) {
  if (needle.empty()) return true;
  const std::string h = to_lower(hay);
  const std::string n = to_lower(needle);
  return h.find(n) != std::string::npos;
}

bool faction_undecided(const AtlasFaction& fac) {
  const std::string c = to_lower(fac.confidence);
  return c == "inferred" || c == "open" || c.empty();
}

bool node_undecided(const AtlasIndex& idx, const AtlasGraphNode& node) {
  if (const AtlasCharacter* ch = find_character(idx, node.id)) {
    return is_character_undecided(*ch);
  }
  if (const AtlasRegion* r = find_region(idx, node.id)) {
    return is_region_undecided(*r);
  }
  if (const AtlasFaction* f = find_faction(idx, node.id)) {
    return faction_undecided(*f);
  }
  return to_lower(node.kind) == "anonymous";
}

std::string display_for(const AtlasIndex& idx, const AtlasGraphNode& node) {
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

void attach_endpoints(const GraphLayoutNode& from, const GraphLayoutNode& to, double& x0,
                      double& y0, double& x1, double& y1) {
  const double dx = to.x - from.x;
  const double dy = to.y - from.y;
  if (std::abs(dx) >= std::abs(dy)) {
    const double dir = (dx >= 0.0) ? 1.0 : -1.0;
    x0 = from.x + dir * from.w * 0.5;
    y0 = from.y;
    x1 = to.x - dir * to.w * 0.5;
    y1 = to.y;
  } else {
    const double dir = (dy >= 0.0) ? 1.0 : -1.0;
    x0 = from.x;
    y0 = from.y + dir * from.h * 0.5;
    x1 = to.x;
    y1 = to.y - dir * to.h * 0.5;
  }
}

double dist_point_segment(double px, double py, double ax, double ay, double bx, double by) {
  const double vx = bx - ax;
  const double vy = by - ay;
  const double len2 = vx * vx + vy * vy;
  if (len2 <= 1e-12) {
    const double dx = px - ax;
    const double dy = py - ay;
    return std::sqrt(dx * dx + dy * dy);
  }
  double t = ((px - ax) * vx + (py - ay) * vy) / len2;
  t = std::clamp(t, 0.0, 1.0);
  const double dx = px - (ax + t * vx);
  const double dy = py - (ay + t * vy);
  return std::sqrt(dx * dx + dy * dy);
}

double dist_to_edge(const GraphLayoutEdge& e, double px, double py) {
  const double mx = (e.x0 + e.x1) * 0.5;
  const double c1x = e.x0 * 0.5 + mx * 0.5;
  const double c1y = e.y0;
  const double c2x = e.x1 * 0.5 + mx * 0.5;
  const double c2y = e.y1;
  double best = 1e9;
  double px0 = e.x0;
  double py0 = e.y0;
  constexpr int kSteps = 24;
  for (int i = 1; i <= kSteps; ++i) {
    const double t = static_cast<double>(i) / kSteps;
    const double u = 1.0 - t;
    const double x = u * u * u * e.x0 + 3.0 * u * u * t * c1x + 3.0 * u * t * t * c2x +
                     t * t * t * e.x1;
    const double y = u * u * u * e.y0 + 3.0 * u * u * t * c1y + 3.0 * u * t * t * c2y +
                     t * t * t * e.y1;
    best = std::min(best, dist_point_segment(px, py, px0, py0, x, y));
    px0 = x;
    py0 = y;
  }
  return best;
}

bool node_matches_query(const GraphLayoutNode& n, std::string_view q) {
  if (q.empty()) return true;
  return contains_ci(n.id, q) || contains_ci(n.display, q) || contains_ci(n.mermaid_id, q) ||
         contains_ci(n.kind, q);
}

bool edge_matches_query(const GraphLayout& layout, const GraphLayoutEdge& e, std::string_view q) {
  if (q.empty()) return true;
  if (contains_ci(e.id, q) || contains_ci(e.key, q) || contains_ci(e.label, q) ||
      contains_ci(e.from, q) || contains_ci(e.to, q) || contains_ci(e.style, q)) {
    return true;
  }
  if (const GraphLayoutNode* a = find_layout_node(layout, e.from)) {
    if (node_matches_query(*a, q)) return true;
  }
  if (const GraphLayoutNode* b = find_layout_node(layout, e.to)) {
    if (node_matches_query(*b, q)) return true;
  }
  return false;
}

}  // namespace

std::string normalize_query(std::string_view raw) {
  std::string out = to_lower(raw);
  auto not_space = [](unsigned char ch) { return !std::isspace(ch); };
  out.erase(out.begin(), std::find_if(out.begin(), out.end(), not_space));
  out.erase(std::find_if(out.rbegin(), out.rend(), not_space).base(), out.end());
  return out;
}

const GraphLayoutNode* find_layout_node(const GraphLayout& layout, std::string_view id) {
  for (const auto& n : layout.nodes) {
    if (n.id == id || n.mermaid_id == id) return &n;
  }
  return nullptr;
}

GraphLayout layout_graph(const AtlasIndex& idx) {
  GraphLayout layout;
  if (idx.graph_nodes.empty()) return layout;

  std::unordered_map<std::string, std::size_t> by_id;
  std::unordered_map<std::string, std::size_t> by_mermaid;
  layout.nodes.reserve(idx.graph_nodes.size());
  for (const auto& src : idx.graph_nodes) {
    GraphLayoutNode n;
    n.id = src.id;
    n.display = display_for(idx, src);
    n.mermaid_id = src.mermaid_id.empty() ? src.id : src.mermaid_id;
    n.kind = src.kind;
    n.subgraph = src.subgraph;
    n.w = kNodeW;
    n.h = kNodeH;
    n.undecided = node_undecided(idx, src);
    by_id[n.id] = layout.nodes.size();
    if (!n.mermaid_id.empty()) by_mermaid[n.mermaid_id] = layout.nodes.size();
    layout.nodes.push_back(std::move(n));
  }

  struct ColSpec {
    std::string id;
    std::string label;
    std::vector<std::size_t> members;
  };
  std::vector<ColSpec> cols;
  std::unordered_set<std::size_t> assigned;

  auto lookup_member = [&](const std::string& member) -> const std::size_t* {
    if (auto it = by_mermaid.find(member); it != by_mermaid.end()) return &it->second;
    if (auto it = by_id.find(member); it != by_id.end()) return &it->second;
    if (auto it = by_id.find(to_lower(member)); it != by_id.end()) return &it->second;
    return nullptr;
  };

  auto add_column = [&](const std::string& id, const std::string& label,
                        const std::vector<std::string>& mermaid_members) {
    ColSpec col;
    col.id = id;
    col.label = label.empty() ? id : label;
    for (const auto& member : mermaid_members) {
      const std::size_t* found = lookup_member(member);
      if (!found || assigned.count(*found) != 0) continue;
      col.members.push_back(*found);
      assigned.insert(*found);
    }
    if (!col.members.empty()) cols.push_back(std::move(col));
  };

  for (const auto& sg : idx.graph_subgraphs) {
    add_column(sg.id, sg.label, sg.members);
  }

  ColSpec other;
  other.id = "other";
  other.label = "Places & mysteries";
  for (std::size_t i = 0; i < layout.nodes.size(); ++i) {
    if (assigned.count(i) == 0) other.members.push_back(i);
  }
  if (!other.members.empty()) cols.push_back(std::move(other));

  std::size_t max_rows = 1;
  for (std::size_t c = 0; c < cols.size(); ++c) {
    max_rows = std::max(max_rows, cols[c].members.size());
    GraphColumn gc;
    gc.id = cols[c].id;
    gc.label = cols[c].label;
    gc.x = kPadX + static_cast<double>(c) * (kNodeW + kColGap);
    gc.y = kPadY - kHeaderH;
    gc.w = kNodeW;
    gc.h = kHeaderH + static_cast<double>(cols[c].members.size()) * (kNodeH + kRowGap);
    layout.columns.push_back(gc);
    for (std::size_t r = 0; r < cols[c].members.size(); ++r) {
      GraphLayoutNode& n = layout.nodes[cols[c].members[r]];
      n.column = static_cast<int>(c);
      n.row = static_cast<int>(r);
      n.column_id = cols[c].id;
      n.column_label = cols[c].label;
      n.x = gc.x + kNodeW * 0.5;
      n.y = kPadY + static_cast<double>(r) * (kNodeH + kRowGap) + kNodeH * 0.5;
    }
  }

  layout.width = kPadX * 2.0 + static_cast<double>(cols.size()) * kNodeW +
                 static_cast<double>(cols.empty() ? 0 : cols.size() - 1) * kColGap;
  layout.height = kPadY * 2.0 + kHeaderH + static_cast<double>(max_rows) * (kNodeH + kRowGap);

  layout.edges.reserve(idx.graph_edges.size());
  for (const auto& src : idx.graph_edges) {
    GraphLayoutEdge e;
    e.id = src.id;
    e.key = src.key;
    e.from = src.from;
    e.to = src.to;
    e.label = src.label;
    e.lore_label = lore_label(src.label);
    e.style = src.style.empty() ? "solid" : src.style;
    e.mechanics = is_mechanics_text(src.label);
    e.undecided = (e.style == "dashed");
    const GraphLayoutNode* a = find_layout_node(layout, e.from);
    const GraphLayoutNode* b = find_layout_node(layout, e.to);
    if (a && b) {
      attach_endpoints(*a, *b, e.x0, e.y0, e.x1, e.y1);
    }
    layout.edges.push_back(std::move(e));
  }
  return layout;
}

void edge_curve_point(const GraphLayoutEdge& e, double t, double& x, double& y) {
  // Same control points the widget draws with.
  const double c1x = e.x0 * 0.55 + e.x1 * 0.45, c1y = e.y0;
  const double c2x = e.x0 * 0.45 + e.x1 * 0.55, c2y = e.y1;
  const double u = 1.0 - t;
  x = u * u * u * e.x0 + 3 * u * u * t * c1x + 3 * u * t * t * c2x + t * t * t * e.x1;
  y = u * u * u * e.y0 + 3 * u * u * t * c1y + 3 * u * t * t * c2y + t * t * t * e.y1;
}

namespace {

struct Box {
  double l, t, r, b;
  bool hits(const Box& o) const { return l < o.r && o.l < r && t < o.b && o.t < b; }
};

// Cuts UTF-8 text to at most max_chars code points, adding "…" when shortened.
std::string elide_utf8(const std::string& text, std::size_t max_chars) {
  std::size_t chars = 0;
  for (std::size_t i = 0; i < text.size(); ++i) {
    if ((static_cast<unsigned char>(text[i]) & 0xC0) != 0x80) {
      if (chars == max_chars) {
        std::string out = text.substr(0, i);
        while (!out.empty() && (out.back() == ' ' || out.back() == ',' || out.back() == ';')) {
          out.pop_back();
        }
        return out + "\u2026";
      }
      ++chars;
    }
  }
  return text;
}

std::size_t utf8_length(const std::string& text) {
  std::size_t n = 0;
  for (unsigned char c : text) n += ((c & 0xC0) != 0x80) ? 1 : 0;
  return n;
}

}  // namespace

std::vector<EdgeLabelPlacement> place_edge_labels(const GraphLayout& layout, const GraphView& view,
                                                  bool show_mechanics,
                                                  const LabelMetrics& m,
                                                  const std::vector<std::size_t>& priority) {
  std::vector<Box> taken;
  for (std::size_t idx : view.visible_nodes) {
    const auto& n = layout.nodes[idx];
    taken.push_back({n.x - n.w * 0.5 - m.pad, n.y - n.h * 0.5 - m.pad, n.x + n.w * 0.5 + m.pad,
                     n.y + n.h * 0.5 + m.pad});
  }
  static constexpr double kTs[] = {0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.18, 0.82};
  static constexpr double kDy[] = {0.0, -1.0, 1.0};
  static_assert(sizeof(kDy) / sizeof(kDy[0]) == 3);
  const std::size_t max_chars =
      static_cast<std::size_t>(std::max(4.0, std::floor(m.max_w / m.char_w)));

  // Priority edges (those of the selected / hovered node) first, in full; then the rest.
  std::vector<std::pair<std::size_t, bool>> order;
  std::unordered_set<std::size_t> visible(view.visible_edges.begin(), view.visible_edges.end());
  std::unordered_set<std::size_t> first;
  for (std::size_t idx : priority) {
    if (visible.count(idx) && first.insert(idx).second) order.emplace_back(idx, true);
  }
  for (std::size_t idx : view.visible_edges) {
    if (!first.count(idx)) order.emplace_back(idx, false);
  }

  std::vector<EdgeLabelPlacement> out;
  for (const auto& [idx, full] : order) {
    const auto& e = layout.edges[idx];
    const std::string& raw = show_mechanics ? e.label : e.lore_label;
    if (raw.empty()) continue;
    const std::string text = elide_utf8(raw, full ? 64 : max_chars);
    const double w = static_cast<double>(utf8_length(text)) * m.char_w + 8.0;
    const double h = m.line_h;
    bool placed = false;
    // Try the curve itself first, then just above/below it, then beside it (same-column
    // edges run vertically through their column, so their label goes into the gap).
    static constexpr double kDx[] = {0.0, 1.0, -1.0};
    for (int attempt = 0; attempt < 9 && !placed; ++attempt) {
      const double dx = kDx[attempt / 3];
      const double dy = kDy[attempt % 3];
      for (double t : kTs) {
        double cx = 0.0, cy = 0.0;
        edge_curve_point(e, t, cx, cy);
        cy += dy * (h + m.pad);
        cx += dx * (w * 0.5 + 92.0);  // 92 = half a node width plus clearance
        const Box box{cx - w * 0.5, cy - h * 0.5, cx + w * 0.5, cy + h * 0.5};
        const Box padded{box.l - m.pad, box.t - m.pad, box.r + m.pad, box.b + m.pad};
        if (box.l < 0.0 || box.r > layout.width || box.t < 0.0 || box.b > layout.height) continue;
        if (std::any_of(taken.begin(), taken.end(), [&](const Box& o) { return padded.hits(o); })) {
          continue;
        }
        taken.push_back(box);
        out.push_back({idx, text, cx, cy, w, h, full});
        placed = true;
        break;
      }
    }
  }
  return out;
}

void apply_graph_filter(const AtlasIndex& idx, const GraphLayout& layout, const GraphFilter& filter,
                        GraphView& out) {
  (void)idx;
  out.visible_nodes.clear();
  out.visible_edges.clear();
  const std::string q = normalize_query(filter.query);

  std::unordered_set<std::string> endpoints;
  for (std::size_t i = 0; i < layout.edges.size(); ++i) {
    const auto& e = layout.edges[i];
    if (filter.undecided_only && !e.undecided) continue;
    if (!edge_matches_query(layout, e, q)) continue;
    out.visible_edges.push_back(i);
    endpoints.insert(e.from);
    endpoints.insert(e.to);
  }

  for (std::size_t i = 0; i < layout.nodes.size(); ++i) {
    const auto& n = layout.nodes[i];
    const bool incident = endpoints.count(n.id) != 0 || endpoints.count(n.mermaid_id) != 0;
    if (filter.undecided_only && !n.undecided && !incident) continue;
    if (!q.empty() && !node_matches_query(n, q) && !incident) continue;
    out.visible_nodes.push_back(i);
  }
}

int hit_test_node(const GraphLayout& layout, const GraphView& view, double world_x,
                  double world_y) {
  for (auto it = view.visible_nodes.rbegin(); it != view.visible_nodes.rend(); ++it) {
    const auto& n = layout.nodes[*it];
    const double half_w = n.w * 0.5;
    const double half_h = n.h * 0.5;
    if (world_x >= n.x - half_w && world_x <= n.x + half_w && world_y >= n.y - half_h &&
        world_y <= n.y + half_h) {
      return static_cast<int>(*it);
    }
  }
  return -1;
}

int hit_test_edge(const GraphLayout& layout, const GraphView& view, double world_x, double world_y,
                  double max_dist) {
  int best = -1;
  double best_d = max_dist;
  for (std::size_t idx : view.visible_edges) {
    const double d = dist_to_edge(layout.edges[idx], world_x, world_y);
    if (d < best_d) {
      best_d = d;
      best = static_cast<int>(idx);
    }
  }
  return best;
}

GraphCanvasFit fit_graph_canvas(double layout_w, double layout_h, double canvas_left,
                                double canvas_top, double canvas_w, double canvas_h,
                                double min_zoom, double max_zoom) {
  GraphCanvasFit fit;
  if (!(layout_w > 1.0) || !(layout_h > 1.0) || !(canvas_w >= 8.0) || !(canvas_h >= 8.0)) {
    return fit;
  }
  if (!(min_zoom > 0.0) || !(max_zoom >= min_zoom)) return fit;
  const double zx = canvas_w / layout_w;
  const double zy = canvas_h / layout_h;
  fit.zoom = std::clamp(std::min(zx, zy) * 0.94, min_zoom, max_zoom);
  const double used_w = layout_w * fit.zoom;
  const double used_h = layout_h * fit.zoom;
  fit.pan_x = canvas_left + (canvas_w - used_w) * 0.5;
  fit.pan_y = canvas_top + (canvas_h - used_h) * 0.5;
  fit.applied = true;
  return fit;
}

std::string format_zoom_readout(double zoom) {
  if (!std::isfinite(zoom)) zoom = 1.0;
  const long scaled = std::lround(zoom * 10.0);
  const bool neg = scaled < 0;
  const long abs_scaled = neg ? -scaled : scaled;
  const long whole = abs_scaled / 10;
  const long frac = abs_scaled % 10;
  std::string out;
  if (neg) out.push_back('-');
  out += std::to_string(whole);
  out.push_back('.');
  out.push_back(static_cast<char>('0' + frac));
  out.push_back('x');
  return out;
}

}  // namespace rp::dashboard::atlas_graph
