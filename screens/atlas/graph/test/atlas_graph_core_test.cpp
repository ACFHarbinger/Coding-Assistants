#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <unordered_set>
#include <vector>

#include "dashboard/screens/atlas/graph/atlas_graph_model.hpp"
#include "dashboard/screens/atlas/shell/atlas_index_model.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS GRAPH CORE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_file(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  check(in.good(), "open fixture " + path.string());
  return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

std::filesystem::path fixture_path() {
  // The shared lane A fixture (control/test/fixtures), so the graph never tests a stale copy.
  return std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path()
             .parent_path().parent_path() / "control" / "test" / "fixtures" / "lore_index_v0.json";
}

}  // namespace

int main() {
  using rp::dashboard::atlas_graph::apply_graph_filter;
  using rp::dashboard::atlas_graph::find_layout_node;
  using rp::dashboard::atlas_graph::GraphFilter;
  using rp::dashboard::atlas_graph::GraphLayout;
  using rp::dashboard::atlas_graph::GraphView;
  using rp::dashboard::atlas_graph::hit_test_edge;
  using rp::dashboard::atlas_graph::hit_test_node;
  using rp::dashboard::atlas_graph::layout_graph;
  using rp::dashboard::atlas_shell::AtlasIndex;
  using rp::dashboard::atlas_shell::is_mechanics_text;
  using rp::dashboard::atlas_shell::parse_lore_index_json;

  const std::string json = read_file(fixture_path());
  AtlasIndex idx;
  std::string err;
  check(parse_lore_index_json(json, idx, &err), "parse lore_index_v0.json: " + err);
  check(idx.index_version == 0, "index_version 0");
  check(idx.graph_nodes.size() == 20, "fixture has 20 §7 nodes (squad 2 included)");
  check(idx.graph_edges.size() == 33, "fixture has 33 §7 edges");

  const GraphLayout layout = layout_graph(idx);
  check(layout.nodes.size() == idx.graph_nodes.size(), "layout node count matches fixture");
  check(layout.edges.size() == idx.graph_edges.size(), "layout edge count matches fixture");
  check(layout.columns.size() >= 3, "playable/bosses/elites columns present");
  check(layout.width > 0.0 && layout.height > 0.0, "layout has extent");

  std::unordered_set<std::string> fixture_nodes;
  for (const auto& n : idx.graph_nodes) fixture_nodes.insert(n.id);
  std::unordered_set<std::string> layout_nodes;
  for (const auto& n : layout.nodes) {
    layout_nodes.insert(n.id);
    check(n.x > 0.0 && n.y > 0.0, "node " + n.id + " has position");
    check(find_layout_node(layout, n.id) != nullptr, "find " + n.id);
  }
  check(layout_nodes == fixture_nodes, "every fixture node id is in the layout");

  std::unordered_set<std::string> fixture_edges;
  std::unordered_set<std::string> fixture_keys;
  for (const auto& e : idx.graph_edges) {
    fixture_edges.insert(e.id);
    fixture_keys.insert(e.key);
  }
  std::unordered_set<std::string> layout_edges;
  std::unordered_set<std::string> layout_keys;
  int dashed = 0;
  int solid = 0;
  int mechanics = 0;
  for (const auto& e : layout.edges) {
    layout_edges.insert(e.id);
    layout_keys.insert(e.key);
    if (e.style == "dashed") ++dashed;
    if (e.style == "solid") ++solid;
    if (e.mechanics) ++mechanics;
    check(e.x0 != 0.0 || e.y0 != 0.0 || e.x1 != 0.0 || e.y1 != 0.0, "edge " + e.id + " routed");
  }
  check(layout_edges == fixture_edges, "every fixture edge id is in the layout");
  check(layout_keys == fixture_keys, "every fixture edge key is in the layout");
  check(dashed >= 3, "dashed (open) edges present");
  check(solid >= 10, "solid (decided) edges present");
  check(mechanics >= 1, "mechanics labels detected via shared is_mechanics_text");

  check(find_layout_node(layout, "charlotte") != nullptr, "charlotte node");
  check(find_layout_node(layout, "Charlotte") != nullptr, "mermaid id Charlotte");
  check(find_layout_node(layout, "conservatory_faction") != nullptr, "faction node");
  check(find_layout_node(layout, "sovereign_sanctum") != nullptr, "region node");
  check(find_layout_node(layout, "client") != nullptr, "anonymous client");
  check(find_layout_node(layout, "childhood_friend") != nullptr, "anonymous friend");

  const auto* playable = find_layout_node(layout, "charlotte");
  const auto* bosses = find_layout_node(layout, "thalassa");
  const auto* elites = find_layout_node(layout, "rose");
  const auto* other = find_layout_node(layout, "sovereign_sanctum");
  check(playable && playable->column_id == "playable", "charlotte in playable column");
  check(bosses && bosses->column_id == "bosses", "thalassa in bosses column");
  check(elites && elites->column_id == "elites", "rose in elites column");
  check(other && other->column_id == "other", "sanctum in other column");

  GraphView all_view;
  GraphFilter show_all;
  show_all.show_mechanics = true;
  apply_graph_filter(idx, layout, show_all, all_view);
  check(all_view.visible_nodes.size() == layout.nodes.size(),
        "mechanics ON shows every fixture node");
  check(all_view.visible_edges.size() == layout.edges.size(),
        "mechanics ON shows every fixture edge");

  GraphView default_view;
  GraphFilter defaults;  // mechanics OFF
  apply_graph_filter(idx, layout, defaults, default_view);
  check(default_view.visible_nodes.size() == layout.nodes.size(),
        "default filter still shows every node");
  check(default_view.visible_edges.size() == layout.edges.size(),
        "default filter keeps every edge (Rule 4 strips labels, not relationships)");
  for (const auto& e : layout.edges) {
    check(!rp::dashboard::atlas_shell::is_mechanics_text(e.lore_label),
          "lore label of " + e.id + " has no mechanics: " + e.lore_label);
  }

  // Label placement: no label box overlaps a node or another label, GDD on and off.
  for (bool mech : {false, true}) {
    GraphView v;
    GraphFilter f;
    f.show_mechanics = mech;
    apply_graph_filter(idx, layout, f, v);
    const auto labels = rp::dashboard::atlas_graph::place_edge_labels(layout, v, mech);
    check(labels.size() >= layout.edges.size() / 2,
          "most edges get a label (" + std::to_string(labels.size()) + ")");
    for (std::size_t i = 0; i < labels.size(); ++i) {
      const auto& a = labels[i];
      check(a.x - a.w / 2 >= 0.0 && a.x + a.w / 2 <= layout.width && a.y - a.h / 2 >= 0.0 &&
                a.y + a.h / 2 <= layout.height,
            "label '" + a.text + "' stays inside the graph");
      for (const auto& n : layout.nodes) {
        const bool hit = a.x - a.w / 2 < n.x + n.w / 2 && n.x - n.w / 2 < a.x + a.w / 2 &&
                         a.y - a.h / 2 < n.y + n.h / 2 && n.y - n.h / 2 < a.y + a.h / 2;
        check(!hit, "label '" + a.text + "' clears node " + n.id);
      }
      for (std::size_t j = i + 1; j < labels.size(); ++j) {
        const auto& b = labels[j];
        const bool hit = a.x - a.w / 2 < b.x + b.w / 2 && b.x - b.w / 2 < a.x + a.w / 2 &&
                         a.y - a.h / 2 < b.y + b.h / 2 && b.y - b.h / 2 < a.y + a.h / 2;
        check(!hit, "labels '" + a.text + "' and '" + b.text + "' do not overlap");
      }
      if (!mech) {
        check(!rp::dashboard::atlas_shell::is_mechanics_text(a.text),
              "GDD off: label '" + a.text + "' has no mechanics");
      }
    }
  }

  int expected_mechanics = 0;
  for (const auto& e : idx.graph_edges) {
    if (is_mechanics_text(e.label)) ++expected_mechanics;
  }
  check(expected_mechanics == mechanics, "layout mechanics flag matches shared detector");

  GraphView dashed_view;
  GraphFilter und;
  und.undecided_only = true;
  und.show_mechanics = true;
  apply_graph_filter(idx, layout, und, dashed_view);
  check(!dashed_view.visible_edges.empty(), "undecided filter keeps dashed edges");
  for (std::size_t i : dashed_view.visible_edges) {
    check(layout.edges[i].style == "dashed", "undecided-only edge is dashed");
  }

  GraphView search_view;
  GraphFilter search;
  search.query = "thalassa";
  search.show_mechanics = true;
  apply_graph_filter(idx, layout, search, search_view);
  bool found_thalassa = false;
  for (std::size_t i : search_view.visible_nodes) {
    if (layout.nodes[i].id == "thalassa") found_thalassa = true;
  }
  check(found_thalassa, "search 'thalassa' keeps the thalassa node");
  check(!search_view.visible_edges.empty(), "search 'thalassa' keeps incident edges");

  const auto* ch = find_layout_node(layout, "charlotte");
  check(ch, "charlotte for hit test");
  if (ch) {
    GraphView hit_view;
    apply_graph_filter(idx, layout, show_all, hit_view);
    const int hit = hit_test_node(layout, hit_view, ch->x, ch->y);
    check(hit >= 0, "hit-test charlotte centre");
    if (hit >= 0) {
      check(layout.nodes[static_cast<std::size_t>(hit)].id == "charlotte",
            "hit-test returns charlotte");
    }
    check(hit_test_node(layout, hit_view, -50.0, -50.0) < 0, "miss outside graph");

    bool found_e02 = false;
    for (const auto& e : layout.edges) {
      if (e.id == "e02") {
        found_e02 = true;
        const int eh = hit_test_edge(layout, hit_view, (e.x0 + e.x1) * 0.5, (e.y0 + e.y1) * 0.5, 24.0);
        check(eh >= 0, "hit-test near e02 midpoint");
      }
    }
    check(found_e02, "fixture edge e02 present");
  }

  using rp::dashboard::atlas_graph::fit_graph_canvas;
  using rp::dashboard::atlas_graph::format_zoom_readout;
  check(format_zoom_readout(1.0) == "1.0x", "zoom readout is 1.0x");
  check(format_zoom_readout(1.44) == "1.4x", "zoom readout rounds 1.44 to 1.4x");
  check(format_zoom_readout(1.46) == "1.5x", "zoom readout rounds 1.46 to 1.5x");
  const auto fitted = fit_graph_canvas(1000.0, 500.0, 0.0, 40.0, 800.0, 400.0);
  const double expect_zoom = std::min(800.0 / 1000.0, 400.0 / 500.0) * 0.94;
  check(fitted.applied, "fit applies on a normal canvas");
  check(std::abs(fitted.zoom - expect_zoom) < 1e-12, "fit uses 94% of the limiting axis");
  check(fitted.zoom >= rp::dashboard::atlas_graph::kGraphMinZoom &&
            fitted.zoom <= rp::dashboard::atlas_graph::kGraphMaxZoom,
        "fit zoom stays inside the clamp");
  const double used_w = 1000.0 * fitted.zoom;
  const double used_h = 500.0 * fitted.zoom;
  check(std::abs(fitted.pan_x - (800.0 - used_w) * 0.5) < 1e-9, "fit centres on x");
  check(std::abs(fitted.pan_y - (40.0 + (400.0 - used_h) * 0.5)) < 1e-9,
        "fit centres in the canvas under the header");
  check(!fit_graph_canvas(1000.0, 500.0, 0.0, 0.0, 4.0, 400.0).applied, "a tiny canvas does not fit");
  check(!fit_graph_canvas(0.0, 500.0, 0.0, 0.0, 800.0, 400.0).applied, "an empty layout does not fit");

  if (g_failures == 0) {
    std::cout << "ATLAS GRAPH CORE PASS\n";
  }
  return g_failures == 0 ? 0 : 1;
}
