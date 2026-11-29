#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/screens/atlas/graph/atlas_graph_path.hpp"

namespace {

using rp::dashboard::atlas_graph::EdgeStatus;
using rp::dashboard::atlas_graph::PathFindOptions;
using rp::dashboard::atlas_graph::PathFindResult;
using rp::dashboard::atlas_graph::edge_status_label;
using rp::dashboard::atlas_graph::find_shortest_paths;
using rp::dashboard::atlas_graph::parse_connect_query;
using rp::dashboard::atlas_shell::AtlasGraphEdge;
using rp::dashboard::atlas_shell::AtlasGraphNode;
using rp::dashboard::atlas_shell::AtlasIndex;
using rp::dashboard::atlas_shell::parse_lore_index_json;

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS GRAPH PATH CORE TEST FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_file(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  check(in.good(), "open fixture " + path.string());
  return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

std::filesystem::path fixture_path() {
  return std::filesystem::path(__FILE__)
             .parent_path()
             .parent_path()
             .parent_path()
             .parent_path()
             .parent_path()
             .parent_path() /
         "control" / "test" / "fixtures" / "lore_index_v0.json";
}

AtlasIndex make_synthetic_chain_index() {
  AtlasIndex idx;
  for (const char* raw_id : {"n0", "n1", "n2", "n3", "n4", "iso"}) {
    const std::string id(raw_id);
    AtlasGraphNode n;
    n.id = id;
    n.display = "Node " + id;
    n.kind = "playable";
    idx.graph_nodes.push_back(n);
  }
  auto add_edge = [&](const std::string& id, const std::string& a, const std::string& b,
                      const std::string& style, const std::string& label) {
    AtlasGraphEdge e;
    e.id = id;
    e.key = id;
    e.from = a;
    e.to = b;
    e.style = style;
    e.label = label;
    e.source.file = "docs/design/lore_bible.md";
    e.source.anchor = "#7-relationship-map";
    e.source.quote = a + " -->|" + label + "| " + b;
    idx.graph_edges.push_back(e);
  };
  add_edge("c1", "n0", "n1", "solid", "step 1");
  add_edge("c2", "n1", "n2", "solid", "step 2");
  add_edge("c3", "n2", "n3", "solid", "step 3");
  add_edge("c4", "n3", "n4", "solid", "step 4");
  // Add an inferred shortcut n0 -.-> n3 (1 hop) to test decided_only vs all.
  add_edge("c_dash", "n0", "n3", "dashed", "unverified shortcut");
  return idx;
}

}  // namespace

int main() {
  // 1. Live lore_index_v0.json fixture tests.
  AtlasIndex idx;
  std::string err;
  const std::string json = read_file(fixture_path());
  check(parse_lore_index_json(json, idx, &err), "parse lore_index_v0.json: " + err);
  check(idx.graph_nodes.size() == 20 && idx.graph_edges.size() == 33,
        "fixture loaded 20 nodes and 33 edges");

  // 1a. Direct 1-hop decided path: Scarlett <-> Thalassa.
  {
    const PathFindResult r = find_shortest_paths(idx, "scarlett", "thalassa");
    check(r.valid_endpoints && r.found && r.hop_count == 1,
          "scarlett <-> thalassa is a 1-hop path");
    check(r.paths.size() == 1, "scarlett <-> thalassa has 1 shortest path");
    check(r.paths[0].all_decided, "scarlett <-> thalassa path is decided");
    check(r.paths[0].steps.size() == 1 && r.paths[0].steps[0].edges.size() == 1,
          "scarlett <-> thalassa has 1 step and 1 edge");
    const auto& ev = r.paths[0].steps[0].edges[0];
    check(ev.id == "e06" && ev.style == "solid" && ev.status == EdgeStatus::Decided &&
              edge_status_label(ev.status) == "decided",
          "e06 is solid / decided");
    check(ev.label == "contract on" && ev.lore_label == "contract on",
          "e06 carries exact label");
    check(ev.source.file == "docs/design/bibles/lore_bible.md" &&
              ev.source.quote.find("contract on") != std::string::npos,
          "e06 carries lore_bible source quote");
    check(r.highlighted_node_ids.size() == 2 && r.highlighted_edge_keys.size() == 1,
          "highlights 2 nodes and 1 edge");
  }

  // 1b. 2-hop decided path: Scarlett <-> Nyxara (via Thalassa).
  {
    const PathFindResult r = find_shortest_paths(idx, "scarlett", "nyxara");
    check(r.found && r.hop_count == 2 && r.paths.size() == 1,
          "scarlett <-> nyxara is a single 2-hop path");
    check(r.paths[0].node_ids == std::vector<std::string>({"scarlett", "thalassa", "nyxara"}),
          "scarlett -> thalassa -> nyxara");
    check(r.paths[0].all_decided, "scarlett -> nyxara is fully decided");
  }

  // 1c. Decided-only vs All edges: Sabine <-> Thalassa.
  //     All edges: 1 hop via e05 (dashed / inferred).
  //     Decided only: 2 hops tied via Charlotte and via Scarlett!
  {
    PathFindOptions all_opts;
    all_opts.decided_only = false;
    const PathFindResult all_r = find_shortest_paths(idx, "sabine", "thalassa", all_opts);
    check(all_r.found && all_r.hop_count == 1 && all_r.paths.size() == 1,
          "sabine <-> thalassa (all) is 1 hop");
    check(!all_r.paths[0].all_decided &&
              all_r.paths[0].steps[0].edges[0].status == EdgeStatus::Inferred,
          "sabine <-> thalassa 1-hop edge e05 is inferred (dashed)");

    PathFindOptions dec_opts;
    dec_opts.decided_only = true;
    const PathFindResult dec_r = find_shortest_paths(idx, "sabine", "thalassa", dec_opts);
    check(dec_r.found && dec_r.hop_count == 2 && dec_r.paths.size() == 2,
          "sabine <-> thalassa (decided only) yields 2 tied 2-hop paths");
    check(dec_r.paths[0].all_decided && dec_r.paths[1].all_decided,
          "both decided-only paths are strictly decided");
    check(dec_r.paths[0].node_ids == std::vector<std::string>({"sabine", "charlotte", "thalassa"}) &&
              dec_r.paths[1].node_ids ==
                  std::vector<std::string>({"sabine", "scarlett", "thalassa"}),
          "tied routes are via Charlotte and via Scarlett");
    // Parallel edges between Charlotte and Thalassa (e02 + e03) both preserved as provenance.
    check(dec_r.paths[0].steps[1].edges.size() == 2,
          "charlotte <-> thalassa hop preserves both parallel §7 edges (e02, e03)");
  }

  // 1d. 3-hop shortest-path ties (all) vs plain no-path (decided only):
  //     childhood_friend <-> vaelen.
  {
    const PathFindResult all_r = find_shortest_paths(idx, "childhood_friend", "vaelen");
    check(all_r.found && all_r.hop_count == 3 && all_r.paths.size() == 2,
          "childhood_friend <-> vaelen (all) yields 2 tied 3-hop paths");
    // Route 1: childhood_friend -> charlotte -> aster -> vaelen (contains e26 'no decided foil' -> Open)
    // Route 2: childhood_friend -> charlotte -> thalassa -> vaelen
    bool saw_open = false;
    bool saw_inferred = false;
    for (const auto& p : all_r.paths) {
      for (const auto& st : p.steps) {
        for (const auto& ev : st.edges) {
          if (ev.status == EdgeStatus::Open) saw_open = true;
          if (ev.status == EdgeStatus::Inferred) saw_inferred = true;
        }
      }
    }
    check(saw_inferred && saw_open,
          "childhood_friend <-> vaelen surfaces both inferred (e01) and open (e26) edge styles");

    PathFindOptions dec_opts;
    dec_opts.decided_only = true;
    const PathFindResult dec_r = find_shortest_paths(idx, "childhood_friend", "vaelen", dec_opts);
    check(dec_r.valid_endpoints && !dec_r.found && dec_r.hop_count == -1,
          "childhood_friend <-> vaelen (decided only) has NO path");
    check(dec_r.paths.empty() && dec_r.highlighted_edge_keys.empty(),
          "no-path returns zero paths and zero highlighted edges (never infers one)");
    check(dec_r.has_inferred_path_when_decided_only && dec_r.inferred_path_hops == 3,
          "records informational 3-hop inferred hint without inventing a decided path");
    check(dec_r.summary.find("No decided-only") != std::string::npos,
          "summary states no decided-only path plainly");
  }

  // 1e. 3-way 3-hop decided tie: seraphine <-> vaelen.
  {
    PathFindOptions dec_opts;
    dec_opts.decided_only = true;
    const PathFindResult r = find_shortest_paths(idx, "seraphine", "vaelen", dec_opts);
    check(r.found && r.hop_count == 3 && r.paths.size() == 3,
          "seraphine <-> vaelen has 3 tied 3-hop decided paths via conservatory_faction");
  }

  // 1f. Disconnected components: charlotte <-> michiko has NO path even with all edges.
  {
    const PathFindResult r = find_shortest_paths(idx, "charlotte", "michiko");
    check(r.valid_endpoints && !r.found && r.paths.empty() && r.highlighted_edge_keys.empty(),
          "charlotte <-> michiko has no §7 path");
    check(!r.has_inferred_path_when_decided_only, "no inferred hint when truly disconnected");
    check(r.summary.find("No §7 path") != std::string::npos,
          "disconnected summary says no path plainly");
  }

  // 1g. Same entity & unknown entity.
  {
    const PathFindResult same = find_shortest_paths(idx, "scarlett", "scarlett");
    check(same.valid_endpoints && same.found && same.hop_count == 0 && same.paths.size() == 1,
          "same entity returns 0-hop trivial path");

    const PathFindResult missing = find_shortest_paths(idx, "scarlett", "ghost_npc");
    check(!missing.valid_endpoints && !missing.found && missing.paths.empty(),
          "unknown endpoint fails cleanly with valid_endpoints=false");
  }

  // 1h. Connect query parsing.
  {
    const auto p1 = parse_connect_query(idx, "Connect Scarlett and Thalassa");
    check(p1.has_value() && p1->first == "scarlett" && p1->second == "thalassa",
          "parse_connect_query handles 'Connect Scarlett and Thalassa'");
    const auto p2 = parse_connect_query(idx, "childhood_friend <-> Vaelen");
    check(p2.has_value() && p2->first == "childhood_friend" && p2->second == "vaelen",
          "parse_connect_query handles 'id <-> Display'");
    const auto p3 = parse_connect_query(idx, "Connect Nobody and Ghost");
    check(!p3.has_value(), "parse_connect_query rejects unknown names");
  }

  // 2. Synthetic max-3-hop cutoff & decided-only shortcut test.
  {
    const AtlasIndex syn = make_synthetic_chain_index();

    // n0 -> n4 via n0 -.-> n3 -> n4 is 2 hops (all edges).
    const PathFindResult with_dash = find_shortest_paths(syn, "n0", "n4");
    check(with_dash.found && with_dash.hop_count == 2,
          "synthetic n0 <-> n4 uses 2-hop inferred shortcut when decided_only=false");

    // With decided_only=true and default max_hops=3: n0->n1->n2->n3->n4 is 4 hops -> CUT OFF!
    PathFindOptions cut_opts;
    cut_opts.max_hops = 3;
    cut_opts.decided_only = true;
    const PathFindResult cut = find_shortest_paths(syn, "n0", "n4", cut_opts);
    check(cut.valid_endpoints && !cut.found && cut.paths.empty(),
          "4-hop decided path is cut off at max_hops=3");
    check(cut.has_inferred_path_when_decided_only && cut.inferred_path_hops == 2,
          "cut-off decided_only notes the 2-hop inferred path without drawing it");

    // Raising max_hops to 4 finds the exact 4-hop decided chain.
    PathFindOptions four_opts;
    four_opts.max_hops = 4;
    four_opts.decided_only = true;
    const PathFindResult four = find_shortest_paths(syn, "n0", "n4", four_opts);
    check(four.found && four.hop_count == 4 &&
              four.paths[0].node_ids == std::vector<std::string>({"n0", "n1", "n2", "n3", "n4"}),
          "max_hops=4 finds the 4-hop decided chain");

    // n0 <-> n3 decided_only=true is exactly 3 hops -> INCLUDED!
    const PathFindResult exact3 = find_shortest_paths(syn, "n0", "n3", cut_opts);
    check(exact3.found && exact3.hop_count == 3, "3-hop decided chain is within max_hops=3");

    // Isolated node has no path.
    const PathFindResult iso = find_shortest_paths(syn, "n0", "iso");
    check(iso.valid_endpoints && !iso.found && iso.paths.empty(),
          "isolated node returns no path");
  }

  if (g_failures > 0) {
    std::cerr << "atlas_graph_path_core_tests FAILED (" << g_failures << " failures)\n";
    return 1;
  }
  std::cout << "atlas_graph_path_core_tests: PASS\n";
  return 0;
}
