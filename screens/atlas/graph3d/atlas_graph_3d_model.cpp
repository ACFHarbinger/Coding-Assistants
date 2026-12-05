#include "dashboard/screens/atlas/graph3d/atlas_graph_3d_model.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <map>
#include <unordered_map>
#include <unordered_set>
#include <utility>

namespace rp::dashboard::atlas_graph_3d {
namespace {

using rp::dashboard::atlas_graph::GraphFilter;
using rp::dashboard::atlas_graph::GraphLayout;
using rp::dashboard::atlas_graph::GraphLayoutNode;
using rp::dashboard::atlas_graph::GraphView;
using rp::dashboard::atlas_graph::apply_graph_filter;
using rp::dashboard::atlas_graph::layout_graph;
using rp::dashboard::atlas_graph::normalize_query;
using rp::dashboard::atlas_shell::AtlasCharacter;
using rp::dashboard::atlas_shell::AtlasFaction;
using rp::dashboard::atlas_shell::AtlasIndex;
using rp::dashboard::atlas_shell::AtlasRegion;
using rp::dashboard::atlas_shell::find_character;
using rp::dashboard::atlas_shell::find_faction;
using rp::dashboard::atlas_shell::find_region;
using rp::dashboard::atlas_shell::regions_for_character;

constexpr double kPi = 3.14159265358979323846;
constexpr double kDegToRad = kPi / 180.0;

std::string to_lower(std::string_view sv) {
  std::string out(sv);
  for (char& ch : out) {
    ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  }
  return out;
}

bool contains_ci(std::string_view hay, std::string_view needle) {
  if (needle.empty()) return true;
  return to_lower(hay).find(to_lower(needle)) != std::string::npos;
}

ConfidenceVisual classify_confidence(const AtlasIndex& idx, const GraphLayoutNode& n,
                                     std::string& conf_out) {
  if (const AtlasCharacter* ch = find_character(idx, n.id)) {
    conf_out = ch->confidence;
  } else if (const AtlasRegion* r = find_region(idx, n.id)) {
    conf_out = r->placement_confidence;
  } else if (const AtlasFaction* f = find_faction(idx, n.id)) {
    conf_out = f->confidence;
  }
  const std::string c = to_lower(conf_out);
  const std::string kind = to_lower(n.kind);
  if (kind == "anonymous" || c == "open") return ConfidenceVisual::Open;
  if (c == "inferred") return ConfidenceVisual::Inferred;
  if (c == "overseer" || c == "doc") return ConfidenceVisual::Decided;
  return n.undecided ? ConfidenceVisual::Inferred : ConfidenceVisual::Decided;
}

enum class SectorKind {
  InnerBoss,
  MidSquad1,
  MidSquad2,
  MidElite,
  OuterOther,
};

SectorKind classify_sector(const AtlasIndex& idx, const GraphLayoutNode& n) {
  const std::string kind = to_lower(n.kind);
  const std::string sub = to_lower(n.subgraph);
  const std::string col = to_lower(n.column_label);

  if (kind == "boss" || contains_ci(sub, "boss") || contains_ci(col, "boss")) {
    return SectorKind::InnerBoss;
  }
  if (const AtlasCharacter* ch = find_character(idx, n.id)) {
    const std::string ck = to_lower(ch->kind);
    if (ck == "boss") return SectorKind::InnerBoss;
    if (ck == "playable") {
      return (ch->squad == 2) ? SectorKind::MidSquad2 : SectorKind::MidSquad1;
    }
    if (ck == "elite") return SectorKind::MidElite;
  }
  if (kind == "playable") {
    if (contains_ci(sub, "2") || contains_ci(col, "squad 2")) return SectorKind::MidSquad2;
    return SectorKind::MidSquad1;
  }
  if (kind == "elite" || contains_ci(sub, "elite") || contains_ci(col, "elite")) {
    return SectorKind::MidElite;
  }
  return SectorKind::OuterOther;
}

std::string accent_for(SectorKind sector, const GraphLayoutNode& n, ConfidenceVisual conf) {
  switch (sector) {
    case SectorKind::InnerBoss:
      return "#d9a74a";  // Gold — Stage Bosses
    case SectorKind::MidSquad1:
      return "#3e9b78";  // Emerald — Playable Squad 1
    case SectorKind::MidSquad2:
      return "#3aa6a6";  // Teal — Playable Squad 2
    case SectorKind::MidElite:
      return "#e38b3b";  // Amber — Stage Elites
    case SectorKind::OuterOther: {
      if (conf == ConfidenceVisual::Open || to_lower(n.kind) == "anonymous") {
        return "#8c7565";  // Slate — Anonymous / Open mystery
      }
      if (to_lower(n.kind) == "faction") return "#a678e2";  // Violet — Factions
      if (to_lower(n.kind) == "region" || to_lower(n.kind) == "place") return "#48b6d4";  // Cyan
      if (conf == ConfidenceVisual::Inferred) return "#e38b3b";  // Inferred amber
      return "#a678e2";
    }
  }
  return "#8c7565";
}

double wrap_angle_deg(double a) {
  while (a > 180.0) a -= 360.0;
  while (a <= -180.0) a += 360.0;
  return a;
}

// Distance that puts the outer ring, plus a little padding, inside a 44° vertical FOV.
// A portrait viewport is limited by the horizontal field, so the camera steps back.
double framing_distance(const Graph3DLayout& layout, double viewport_aspect) {
  const double aspect =
      (std::isfinite(viewport_aspect) && viewport_aspect > 0.05) ? viewport_aspect : (16.0 / 9.0);
  const double outer = std::max(layout.outer_ring_radius, 80.0);
  const double y_span = std::max(layout.outer_ring_y - layout.floor_y, 40.0);
  const double radius = std::hypot(outer + 46.0, y_span * 0.5 + 34.0);
  constexpr double kFovDeg = 44.0;
  const double tan_v = std::tan(kFovDeg * 0.5 * kDegToRad);
  const double tan_lim = std::min(tan_v, tan_v * aspect);
  const double dist = (radius * 1.16) / std::max(tan_lim, 0.05);
  return std::clamp(dist, OrbitCamera3D::kMinDistance, OrbitCamera3D::kMaxDistance);
}

}  // namespace

void OrbitCamera3D::reset() {
  yaw_deg = -24.0;
  pitch_deg = 26.0;
  distance = 860.0;
  target = {0.0, 12.0, 0.0};
}

void OrbitCamera3D::orbit_by(double delta_yaw_deg, double delta_pitch_deg) {
  yaw_deg = wrap_angle_deg(yaw_deg + delta_yaw_deg);
  pitch_deg = std::clamp(pitch_deg + delta_pitch_deg, kMinPitchDeg, kMaxPitchDeg);
}

void OrbitCamera3D::zoom_by(double scale_factor) {
  if (!std::isfinite(scale_factor) || scale_factor <= 0.0) return;
  distance = std::clamp(distance * scale_factor, kMinDistance, kMaxDistance);
}

void OrbitCamera3D::pan_by(double dx_pixels, double dy_pixels, double viewport_height) {
  const double h = std::max(viewport_height, 100.0);
  // Pan speed scales linearly with camera distance so dragging feels 1:1 at any zoom.
  const double world_per_px = (distance * 0.85) / h;
  const double yaw = yaw_deg * kDegToRad;
  const double pitch = pitch_deg * kDegToRad;

  // Camera right vector in XZ plane:
  const double rx = std::cos(yaw);
  const double rz = -std::sin(yaw);

  // Camera up vector:
  const double ux = -std::sin(yaw) * std::sin(pitch);
  const double uy = std::cos(pitch);
  const double uz = -std::cos(yaw) * std::sin(pitch);

  target.x += (-dx_pixels * rx + dy_pixels * ux) * world_per_px;
  target.y += (dy_pixels * uy) * world_per_px;
  target.z += (-dx_pixels * rz + dy_pixels * uz) * world_per_px;

  // Keep pan target within reasonable graph bounds so user cannot get completely lost.
  target.x = std::clamp(target.x, -700.0, 700.0);
  target.y = std::clamp(target.y, -350.0, 450.0);
  target.z = std::clamp(target.z, -700.0, 700.0);
}

void OrbitCamera3D::focus_on(const Vec3& world_pos, double focus_distance) {
  target = world_pos;
  distance = std::clamp(focus_distance, kMinDistance, kMaxDistance);
}

Vec3 OrbitCamera3D::eye_position() const {
  const double yaw = yaw_deg * kDegToRad;
  const double pitch = pitch_deg * kDegToRad;
  const double cos_p = std::cos(pitch);
  return {
      target.x + distance * cos_p * std::sin(yaw),
      target.y + distance * std::sin(pitch),
      target.z + distance * cos_p * std::cos(yaw),
  };
}

OrbitCamera3D lerp_camera(const OrbitCamera3D& from, const OrbitCamera3D& to, double t,
                          bool reduced_motion) {
  if (reduced_motion || t >= 1.0) return to;
  if (t <= 0.0) return from;
  // OutCubic easing: 1 - (1 - t)^3
  const double inv = 1.0 - std::clamp(t, 0.0, 1.0);
  const double e = 1.0 - inv * inv * inv;

  OrbitCamera3D out;
  // Shortest-path angular lerp for yaw.
  const double dyaw = wrap_angle_deg(to.yaw_deg - from.yaw_deg);
  out.yaw_deg = wrap_angle_deg(from.yaw_deg + dyaw * e);
  out.pitch_deg = from.pitch_deg + (to.pitch_deg - from.pitch_deg) * e;
  out.distance = from.distance + (to.distance - from.distance) * e;
  out.target.x = from.target.x + (to.target.x - from.target.x) * e;
  out.target.y = from.target.y + (to.target.y - from.target.y) * e;
  out.target.z = from.target.z + (to.target.z - from.target.z) * e;
  return out;
}

std::string camera_preset_label(CameraPreset preset) {
  switch (preset) {
    case CameraPreset::Reset:
      return "Reset";
    case CameraPreset::Fit:
      return "Fit";
    case CameraPreset::Front:
      return "Front";
    case CameraPreset::ThreeQuarter:
      return "Three-quarter";
    case CameraPreset::Top:
      return "Top";
  }
  return "Reset";
}

OrbitCamera3D camera_for_preset(CameraPreset preset, const Graph3DLayout& layout,
                                double viewport_aspect) {
  OrbitCamera3D cam;
  cam.reset();
  if (preset == CameraPreset::Reset) return cam;

  cam.target = {0.0, 12.0, 0.0};
  cam.distance = framing_distance(layout, viewport_aspect);
  switch (preset) {
    case CameraPreset::Fit:
      cam.yaw_deg = -18.0;
      cam.pitch_deg = 30.0;
      break;
    case CameraPreset::Front:
      cam.yaw_deg = 0.0;
      cam.pitch_deg = 8.0;
      break;
    case CameraPreset::ThreeQuarter:
      cam.yaw_deg = -48.0;
      cam.pitch_deg = 34.0;
      break;
    case CameraPreset::Top:
      cam.yaw_deg = -16.0;
      cam.pitch_deg = 72.0;
      break;
    case CameraPreset::Reset:
      break;
  }
  return cam;
}

std::string make_monogram(std::string_view display, std::string_view kind) {
  if (to_lower(kind) == "anonymous") return "?";
  std::string out;
  bool take_next = true;
  for (unsigned char c : display) {
    if (std::isalnum(c)) {
      if (take_next) {
        out.push_back(static_cast<char>(std::toupper(c)));
        take_next = false;
        if (out.size() == 2) break;
      }
    } else if (c == ' ' || c == '-' || c == '_') {
      take_next = true;
    }
  }
  if (out.size() == 1) {
    // Take second alphanumeric character from the single word (e.g. "Thalassa" -> "TH").
    bool skipped_first = false;
    for (unsigned char c : display) {
      if (std::isalnum(c)) {
        if (!skipped_first) {
          skipped_first = true;
        } else {
          out.push_back(static_cast<char>(std::toupper(c)));
          break;
        }
      }
    }
  }
  return out.empty() ? "?" : out;
}

std::string build_portrait_request_path(std::string_view character_id, bool safe_share,
                                        std::string_view size) {
  const std::string sz = (size == "full") ? "full" : "thumb";
  return "/lore/portrait/" + std::string(character_id) + "?size=" + sz +
         (safe_share ? "&safe=1" : "&safe=0");
}

std::string edge_display_label(const Graph3DEdge& edge, bool show_mechanics) {
  return show_mechanics ? edge.label : edge.lore_label;
}

int find_node_3d_index(const Graph3DLayout& layout, std::string_view id) {
  if (id.empty()) return -1;
  for (std::size_t i = 0; i < layout.nodes.size(); ++i) {
    if (layout.nodes[i].id == id || layout.nodes[i].mermaid_id == id) {
      return static_cast<int>(i);
    }
  }
  const std::string needle = to_lower(id);
  for (std::size_t i = 0; i < layout.nodes.size(); ++i) {
    if (to_lower(layout.nodes[i].id) == needle ||
        to_lower(layout.nodes[i].mermaid_id) == needle) {
      return static_cast<int>(i);
    }
  }
  return -1;
}

Graph3DLayout layout_graph_3d(const AtlasIndex& idx) {
  Graph3DLayout out;
  const GraphLayout base = layout_graph(idx);
  if (base.nodes.empty()) return out;

  out.nodes.reserve(base.nodes.size());
  std::vector<std::size_t> bosses;
  std::vector<std::size_t> squad1;
  std::vector<std::size_t> squad2;
  std::vector<std::size_t> elites;
  std::vector<std::size_t> outer;

  for (std::size_t i = 0; i < base.nodes.size(); ++i) {
    const auto& src = base.nodes[i];
    Graph3DNode n;
    n.id = src.id;
    n.display = src.display;
    n.mermaid_id = src.mermaid_id;
    n.kind = src.kind;
    n.subgraph = src.subgraph;
    n.group_label = src.column_label;
    n.undecided = src.undecided;
    n.confidence_visual = classify_confidence(idx, src, n.confidence);

    const SectorKind sector = classify_sector(idx, src);
    n.accent_hex = accent_for(sector, src, n.confidence_visual);
    n.monogram = make_monogram(n.display, n.kind);

    if (const AtlasCharacter* ch = find_character(idx, n.id)) {
      n.has_portrait = ch->portrait.available;
      n.portrait_path = ch->portrait.path;
      n.portrait_tier = ch->portrait.tier;
      const auto regs = regions_for_character(idx, ch->id);
      if (!regs.empty()) n.linked_region_id = regs.front().region_id;
    } else if (const AtlasRegion* r = find_region(idx, n.id)) {
      n.linked_region_id = r->id;
    }

    switch (sector) {
      case SectorKind::InnerBoss:
        n.ring = RingTier::InnerBoss;
        n.radius = 33.0;
        bosses.push_back(i);
        break;
      case SectorKind::MidSquad1:
        n.ring = RingTier::MidRoster;
        n.radius = 27.0;
        squad1.push_back(i);
        break;
      case SectorKind::MidSquad2:
        n.ring = RingTier::MidRoster;
        n.radius = 27.0;
        squad2.push_back(i);
        break;
      case SectorKind::MidElite:
        n.ring = RingTier::MidRoster;
        n.radius = 28.0;
        elites.push_back(i);
        break;
      case SectorKind::OuterOther:
        n.ring = RingTier::OuterMystery;
        n.radius = 24.0;
        outer.push_back(i);
        break;
    }
    out.nodes.push_back(std::move(n));
  }

  // Place nodes along a circular arc (angle_deg = 0 at +Z facing the viewer,
  // rotating counter-clockwise toward +X, -Z, -X).
  auto place_arc = [&](const std::vector<std::size_t>& indices, double radius, double start_deg,
                       double end_deg, double base_y, double wave_y, bool full_circle) {
    const std::size_t count = indices.size();
    if (count == 0) return;
    for (std::size_t k = 0; k < count; ++k) {
      double angle_deg = start_deg;
      if (full_circle) {
        angle_deg = start_deg + (360.0 * static_cast<double>(k)) / static_cast<double>(count);
      } else if (count > 1) {
        const double frac = static_cast<double>(k) / static_cast<double>(count - 1);
        angle_deg = start_deg + (end_deg - start_deg) * frac;
      } else {
        angle_deg = 0.5 * (start_deg + end_deg);
      }
      const double rad = angle_deg * kDegToRad;
      const double y_off = (count > 1) ? ((k % 2 == 0 ? 1.0 : -1.0) * wave_y) : 0.0;
      auto& node = out.nodes[indices[k]];
      node.position = {
          radius * std::sin(rad),
          base_y + y_off,
          radius * std::cos(rad),
      };
    }
  };

  // Ring 0 (inner gold core): Stage Bosses at Y = 0, hero-forward angle.
  place_arc(bosses, out.inner_ring_radius, 25.0, 385.0, 0.0, 4.0, true);

  // Ring 1 (mid roster ring):
  //   Squad 1 playables: front-left arc (-115° .. -25°), slightly lower Y (-10)
  //   Squad 2 playables: back-left arc (155° .. 225°), slightly higher Y (+16)
  //   Stage Elites: right arc (30° .. 125°), balanced Y (+4)
  place_arc(squad1, out.mid_ring_radius, -112.0, -28.0, -10.0, 9.0, false);
  place_arc(squad2, out.mid_ring_radius, 152.0, 224.0, 16.0, 9.0, false);
  place_arc(elites, out.mid_ring_radius, 28.0, 122.0, 4.0, 10.0, false);

  // Ring 2 (outer elevated arc): Places, Factions & Mysteries floating above at Y = +74.
  place_arc(outer, out.outer_ring_radius, -160.0, 160.0, out.outer_ring_y, 12.0, false);

  // Build 3D curved quadratic Bézier edges with deterministic pair-spread so parallel or
  // anti-parallel edges between the same two characters never overlap or Z-fight.
  std::map<std::pair<std::size_t, std::size_t>, int> pair_counts;
  out.edges.reserve(base.edges.size());
  for (const auto& src : base.edges) {
    const int ai = find_node_3d_index(out, src.from);
    const int bi = find_node_3d_index(out, src.to);
    if (ai < 0 || bi < 0) continue;

    Graph3DEdge e;
    e.id = src.id;
    e.key = src.key;
    e.from = out.nodes[static_cast<std::size_t>(ai)].id;
    e.to = out.nodes[static_cast<std::size_t>(bi)].id;
    e.label = src.label;
    e.lore_label = src.lore_label;
    e.style = src.style.empty() ? "solid" : src.style;
    e.from_index = static_cast<std::size_t>(ai);
    e.to_index = static_cast<std::size_t>(bi);
    e.mechanics = src.mechanics;
    e.undecided = src.undecided;

    out.nodes[e.from_index].degree++;
    if (e.to_index != e.from_index) out.nodes[e.to_index].degree++;

    const Vec3 p0 = out.nodes[e.from_index].position;
    const Vec3 p1 = out.nodes[e.to_index].position;
    const double dx = p1.x - p0.x;
    const double dy = p1.y - p0.y;
    const double dz = p1.z - p0.z;
    const double chord = std::sqrt(dx * dx + dy * dy + dz * dz);

    const auto canon_pair =
        std::make_pair(std::min(e.from_index, e.to_index), std::max(e.from_index, e.to_index));
    const int slot = pair_counts[canon_pair]++;
    const double lateral_sign = (slot == 0) ? 0.0 : ((slot % 2 == 1) ? 1.0 : -1.0);
    const double lateral_mag = (slot == 0) ? 0.0 : (22.0 * ((slot + 1) / 2));

    // Horizontal perpendicular to chord for clean parallel edge separation.
    const double horiz_len = std::hypot(dx, dz);
    const double px = (horiz_len > 1e-4) ? (-dz / horiz_len) : 1.0;
    const double pz = (horiz_len > 1e-4) ? (dx / horiz_len) : 0.0;

    // Gentle upward arc proportional to chord distance so long cross-ring ribbons soar cleanly.
    const double arch_y = 26.0 + std::min(125.0, chord * 0.18) + (slot * 14.0);

    e.p0 = p0;
    e.p1 = p1;
    e.ctrl = {
        0.5 * (p0.x + p1.x) + px * lateral_sign * lateral_mag,
        0.5 * (p0.y + p1.y) + arch_y,
        0.5 * (p0.z + p1.z) + pz * lateral_sign * lateral_mag,
    };

    out.edges.push_back(std::move(e));
  }

  return out;
}

Vec3 eval_edge_3d(const Graph3DEdge& edge, double t) {
  const double tc = std::clamp(t, 0.0, 1.0);
  const double u = 1.0 - tc;
  return {
      u * u * edge.p0.x + 2.0 * u * tc * edge.ctrl.x + tc * tc * edge.p1.x,
      u * u * edge.p0.y + 2.0 * u * tc * edge.ctrl.y + tc * tc * edge.p1.y,
      u * u * edge.p0.z + 2.0 * u * tc * edge.ctrl.z + tc * tc * edge.p1.z,
  };
}

void apply_graph_3d_filter(const AtlasIndex& idx, const Graph3DLayout& layout,
                           const Graph3DFilter& filter, Graph3DViewState& out) {
  out.visible_nodes.clear();
  out.visible_edges.clear();
  out.node_opacity.assign(layout.nodes.size(), 1.0);
  out.edge_opacity.assign(layout.edges.size(), 0.62);
  out.node_is_neighbor.assign(layout.nodes.size(), false);
  out.edge_is_incident.assign(layout.edges.size(), false);
  out.focus_node_index = -1;
  out.incident_edge_count = 0;
  out.background_edge_opacity = 0.62;

  const std::string q = normalize_query(filter.query);

  auto node_matches = [&](const Graph3DNode& n) -> bool {
    if (q.empty()) return true;
    return contains_ci(n.id, q) || contains_ci(n.display, q) || contains_ci(n.mermaid_id, q) ||
           contains_ci(n.kind, q) || contains_ci(n.group_label, q);
  };

  auto edge_matches = [&](const Graph3DEdge& e) -> bool {
    if (q.empty()) return true;
    if (contains_ci(e.id, q) || contains_ci(e.key, q) || contains_ci(e.label, q) ||
        contains_ci(e.from, q) || contains_ci(e.to, q) || contains_ci(e.style, q)) {
      return true;
    }
    return node_matches(layout.nodes[e.from_index]) || node_matches(layout.nodes[e.to_index]);
  };

  // Reuse the same inclusion rules as the 2D graph filter (incident endpoints stay visible).
  (void)idx;
  std::unordered_set<std::size_t> incident_nodes;
  for (std::size_t i = 0; i < layout.edges.size(); ++i) {
    const auto& e = layout.edges[i];
    if (filter.undecided_only && !e.undecided) continue;
    if (!edge_matches(e)) continue;
    out.visible_edges.push_back(i);
    incident_nodes.insert(e.from_index);
    incident_nodes.insert(e.to_index);
  }

  for (std::size_t i = 0; i < layout.nodes.size(); ++i) {
    const auto& n = layout.nodes[i];
    const bool inc = incident_nodes.count(i) != 0;
    if (filter.undecided_only && !n.undecided && !inc) continue;
    if (!q.empty() && !node_matches(n) && !inc) continue;
    out.visible_nodes.push_back(i);
  }

  // 1-hop neighborhood dimming: hovered takes live preview priority, else selected.
  int focus = -1;
  if (!filter.hovered_id.empty()) {
    focus = find_node_3d_index(layout, filter.hovered_id);
  }
  if (focus < 0 && !filter.selected_id.empty()) {
    focus = find_node_3d_index(layout, filter.selected_id);
  }
  out.focus_node_index = focus;

  if (focus >= 0) {
    const std::size_t fidx = static_cast<std::size_t>(focus);
    out.background_edge_opacity = 0.18;  // U0 spec §4.2: non-adjacent edges dimmed to 18%.
    std::fill(out.node_opacity.begin(), out.node_opacity.end(), 0.42);
    std::fill(out.edge_opacity.begin(), out.edge_opacity.end(), 0.18);
    out.node_opacity[fidx] = 1.0;
    out.node_is_neighbor[fidx] = true;

    for (std::size_t ei : out.visible_edges) {
      const auto& e = layout.edges[ei];
      if (e.from_index == fidx || e.to_index == fidx) {
        out.edge_is_incident[ei] = true;
        out.edge_opacity[ei] = 0.94;
        out.node_is_neighbor[e.from_index] = true;
        out.node_is_neighbor[e.to_index] = true;
        out.node_opacity[e.from_index] = 1.0;
        out.node_opacity[e.to_index] = 1.0;
        out.incident_edge_count++;
      }
    }
  }
}

}  // namespace rp::dashboard::atlas_graph_3d
