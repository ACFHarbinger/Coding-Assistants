// Qt-free tests for the ca-memory core: parsing, search paths, request bodies, display
// helpers and the radial graph layout.

#include <cmath>
#include <iostream>
#include <set>
#include <string>

#include "screens/ca_memory/ca_memory_core.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

using namespace rp::dashboard::agents::memory;

const char* kRecord = R"({"id":"m1","scope":"global","workspace_path":null,"tier":"episodic",
  "agent_id":"claude","title":"Checkout retry","body":"Retry three times.\nThen fail.",
  "tags_json":"[\"checkout\",\"payments\"]","created_at":"2026-12-11T10:00:00Z",
  "updated_at":"2026-12-11T11:00:00Z","stale":false,"source_event_id":null,"tool":null)";

void test_parsing() {
  std::vector<Memory> found;
  check(parse_memories(std::string("[") + kRecord + "}]", found), "list parses");
  check(found.size() == 1 && found[0].tags.size() == 2 && found[0].tags[1] == "payments", "tags_json decoded");
  check(!found[0].has_score && found[0].hops == -1 && found[0].workspace_path.empty(), "no score, no hops");
  check(parse_memories(std::string("[") + kRecord + ",\"score\":0.7349}]", found) && found[0].has_score &&
            score_text(found[0]) == "0.735",
        "search hits carry a score");
  std::string error;
  check(!parse_memories("{}", found, &error) && !error.empty(), "an object is not a list");

  Memory one;
  check(parse_memory(std::string(kRecord) + "}", one) && one.id == "m1", "one record");

  std::vector<Link> links;
  check(parse_links(R"([{"id":"l1","from_memory_id":"a","to_memory_id":"b","relation":null,
                         "created_by":"human","created_at":"t"}])",
                    links),
        "links parse");
  check(links.size() == 1 && links[0].relation.empty() && relation_text(links[0]) == "related",
        "null relation reads as related");
  check(other_end(links[0], "a") == "b" && other_end(links[0], "b") == "a", "other end");
  check(direction_arrow(links[0], "a") == "->" && direction_arrow(links[0], "b") == "<-", "direction");

  Graph graph;
  check(parse_graph(std::string(R"({"memory_id":"m1","depth":2,"nodes":[)") + kRecord +
                        R"(,"hops":0}],"links":[],"total_nodes":9,"node_limit":200,"truncated":true})",
                    graph),
        "graph parses");
  check(graph.depth == 2 && graph.nodes.size() == 1 && graph.nodes[0].hops == 0 && graph.truncated &&
            graph.total_nodes == 9,
        "graph fields");
  check(graph_summary(graph) ==
            "1 memories, 0 links, depth 2; showing the nearest 1 of 9 (server limit 200)",
        "summary says the reply was cut");
  check(!parse_graph(R"({"nodes":1})", graph, &error), "a non-graph is refused");
}

void test_paths() {
  Filters none;
  check(list_path(none) == "/ca/memory", "plain list");
  Filters all{"episodic", "workspace", true};
  check(list_path(all) == "/ca/memory?scope=workspace&tier=episodic&include_stale=true", "filtered list");
  check(search_path(SearchMode::kPlain, "", all) == list_path(all), "empty query lists");
  check(search_path(SearchMode::kPlain, "a b", all) == "/ca/memory/search?query=a%20b", "plain search");
  check(search_path(SearchMode::kSemantic, "x", none) == "/ca/memory/search/semantic?query=x&limit=30",
        "semantic search");
  check(search_path(SearchMode::kHybrid, "x", all, 5) ==
            "/ca/memory/search/hybrid?query=x&limit=5&scope=workspace&tier=episodic",
        "hybrid search with filters");
  check(links_path("m 1") == "/ca/memory/m%201/links", "links path");
  check(graph_path("m1", 9) == "/ca/memory/graph?memory_id=m1&depth=3", "depth clamped up to 3");
  check(graph_path("m1", 0) == "/ca/memory/graph?memory_id=m1&depth=1", "depth clamped down to 1");
  check(stale_path("m1") == "/ca/memory/m1/stale" && promote_path("m1") == "/ca/memory/m1/promote" &&
            memory_path("m1") == "/ca/memory/m1" && unlink_path("l1") == "/ca/memory/links/l1",
        "action paths");

  std::vector<Memory> hits(3);
  hits[0].tier = "episodic";
  hits[0].scope = "global";
  hits[1].tier = "episodic";
  hits[1].scope = "workspace";
  hits[2].tier = "semantic";
  hits[2].scope = "workspace";
  check(filter_plain(hits, {"episodic", "", false}).size() == 2, "tier filter");
  check(filter_plain(hits, {"episodic", "workspace", false}).size() == 1, "tier and scope filter");
}

void test_bodies_and_labels() {
  check(link_body("a", "b", "") ==
            R"({"from_memory_id":"a","to_memory_id":"b","relation":null,"created_by":"human"})",
        "link body, no relation");
  check(link_body("a", "b", "cites").find(R"("relation":"cites")") != std::string::npos, "link relation");
  check(stale_body(true) == R"({"stale":true})" && stale_body(false) == R"({"stale":false})", "stale body");
  check(promote_body("semantic") == R"({"to_tier":"semantic"})", "promote body");

  Memory m;
  m.id = "0123456789";
  m.body = "First line\nsecond";
  check(memory_label(m) == "First line", "label falls back to the body's first line");
  m.title = "Title";
  check(memory_label(m) == "Title", "title wins");
  m.title = "\xc3\xa9\xc3\xa9\xc3\xa9\xc3\xa9";  // four e-acute
  check(memory_label(m, 2) == "\xc3\xa9\xc3\xa9...", "cut counts code points, not bytes");
  Memory empty;
  empty.id = "abcdef123456";
  check(memory_label(empty) == "abcdef12", "id prefix when nothing else");
  m.tags = {"a", "b"};
  check(tags_text(m) == "a, b", "tags");
  Memory scored;
  scored.has_score = true;
  scored.score = 1.4;
  check(score_text(scored) == "1.4", "raw score");
  scored.score = 0.032786883;
  check(score_text(scored) == "0.0328", "hybrid scores are small and stay readable");
  check(tiers().size() == 3 && scopes().size() == 2, "tiers and scopes");
}

Memory node(const std::string& id, int hops) {
  Memory m;
  m.id = id;
  m.hops = hops;
  return m;
}

Link edge(const std::string& id, const std::string& from, const std::string& to, const std::string& rel = "") {
  return {id, from, to, rel, "human", "t"};
}

void test_layout() {
  Graph g;
  g.nodes = {node("c", 0), node("a", 1), node("b", 1), node("x", 2), node("y", 2)};
  g.links = {edge("1", "c", "a", "agrees"), edge("2", "a", "c"), edge("3", "c", "b"), edge("4", "a", "x"),
             edge("5", "b", "y")};
  const auto places = layout_graph(g);
  check(places.size() == 5, "every node placed");
  check(places[0].x == 0.0 && places[0].y == 0.0, "centre at the origin");
  const double r1 = std::hypot(places[1].x, places[1].y);
  const double r2 = std::hypot(places[3].x, places[3].y);
  check(std::fabs(r1 - std::hypot(places[2].x, places[2].y)) < 1e-6, "hop-1 nodes share a ring");
  check(r1 >= kRingGap - 1e-6 && r2 > r1, "outer rings are farther");
  std::set<std::pair<long, long>> spots;
  for (const auto& p : places) spots.insert({std::lround(p.x), std::lround(p.y)});
  check(spots.size() == 5, "no two nodes on one spot");
  // x hangs off a, y off b: each sits on a's or b's side of the outer ring.
  const double ax = places[1].x, bx = places[2].x;
  check((places[3].x - places[4].x) * (ax - bx) >= 0.0, "outer nodes follow their neighbours");

  Graph crowded;
  crowded.nodes.push_back(node("c", 0));
  for (int i = 0; i < 60; ++i) crowded.nodes.push_back(node("n" + std::to_string(i), 1));
  const auto wide = layout_graph(crowded);
  const double r = std::hypot(wide[1].x, wide[1].y);
  check(2.0 * 3.14159 * r / 60.0 >= kNodeSpacing - 1.0, "a crowded ring widens to fit its nodes");

  const auto groups = group_edges(g);
  check(groups.size() == 4, "parallel links draw as one edge");
  check(groups[0].a == 0 && groups[0].b == 1 && groups[0].count == 2 && groups[0].label == "agrees, related (x2)",
        "the merged edge lists its relations and count");
  Graph lone;
  lone.nodes = {node("c", 0)};
  lone.links = {edge("1", "c", "gone")};
  check(layout_graph(lone).size() == 1 && group_edges(lone).empty(), "links to missing nodes are skipped");
  check(layout_graph(Graph{}).empty(), "empty graph");
}

}  // namespace

int main() {
  test_parsing();
  test_paths();
  test_bodies_and_labels();
  test_layout();
  if (g_failures == 0) {
    std::cout << "ca_memory_core_tests: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_memory_core_tests: " << g_failures << " failure(s)\n";
  return 1;
}
