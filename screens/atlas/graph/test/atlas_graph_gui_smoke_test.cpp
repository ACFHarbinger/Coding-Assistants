#include <QApplication>
#include <QImage>

#include <clocale>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/testutil/isolated_settings.hpp"
#include "dashboard/screens/atlas/graph/atlas_graph_widget.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "ATLAS GRAPH GUI SMOKE FAIL: " << msg << "\n";
    ++g_failures;
  }
}

std::string read_file(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  check(in.good(), "open fixture " + path.string());
  return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

std::filesystem::path fixture_path() {
  return std::filesystem::path(__FILE__).parent_path().parent_path().parent_path().parent_path()
             .parent_path().parent_path() / "control" / "test" / "fixtures" / "lore_index_v0.json";
}

bool image_not_blank(const QImage& img) {
  if (img.isNull() || img.width() < 8 || img.height() < 8) return false;
  const QRgb first = img.pixel(img.width() / 2, img.height() / 2);
  for (int y = 8; y < img.height() - 8; y += 7) {
    for (int x = 8; x < img.width() - 8; x += 7) {
      if (img.pixel(x, y) != first) return true;
    }
  }
  return false;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);
  std::setlocale(LC_NUMERIC, "C");

  const std::string json = read_file(fixture_path());
  rp::dashboard::atlas_graph::AtlasGraphWidget w;
  w.resize(1100, 720);
  std::string err;
  check(w.set_index_json(json, &err), "set_index_json: " + err);
  w.set_show_mechanics(true);
  w.show();
  app.processEvents();
  w.fit_to_window();
  app.processEvents();

  check(w.layout_node_count() == 20, "widget layout has 20 nodes");
  check(w.layout_edge_count() == 33, "widget layout has 33 edges");
  check(w.visible_node_count() == 20, "mechanics ON shows 20 nodes");
  check(w.visible_edge_count() == 33, "mechanics ON shows 33 edges");

  w.set_show_mechanics(false);
  app.processEvents();
  check(w.visible_edge_count() == 33, "mechanics OFF keeps every relationship");
  for (const auto& lab : w.edge_labels()) {
    check(lab.text.find("gate") == std::string::npos, "mechanics OFF: no gate title in labels");
  }
  check(w.visible_node_count() == 20, "mechanics OFF still shows every node");

  const auto* ch = rp::dashboard::atlas_graph::find_layout_node(w.layout(), "charlotte");
  check(ch != nullptr, "charlotte in widget layout");
  w.set_selected_entity(QStringLiteral("charlotte"));
  check(w.selected_entity() == QStringLiteral("charlotte"), "selected charlotte");

  const QImage grab = w.grab().toImage();
  check(!grab.isNull(), "grabbed widget image");
  check(image_not_blank(grab), "graph paint is not a flat fill");

  w.set_undecided_only(true);
  w.set_show_mechanics(true);
  app.processEvents();
  check(w.visible_edge_count() > 0, "undecided-only still has dashed edges");
  for (std::size_t i : w.view().visible_edges) {
    check(w.layout().edges[i].style == "dashed", "visible edge is dashed under undecided filter");
  }

  w.set_undecided_only(false);
  w.set_search_query(QStringLiteral("sanctum"));
  app.processEvents();
  bool saw_sanctum = false;
  for (std::size_t i : w.view().visible_nodes) {
    if (w.layout().nodes[i].id == "sovereign_sanctum") saw_sanctum = true;
  }
  check(saw_sanctum, "search sanctum keeps the region node");

  // #313: path-finder highlight overlay & clear.
  w.set_search_query({});
  app.processEvents();
  const auto st_path =
      rp::dashboard::atlas_graph::find_shortest_paths(w.index(), "scarlett", "thalassa");
  w.set_highlighted_paths(st_path);
  app.processEvents();
  check(w.has_highlighted_paths() && w.highlighted_node_count() == 2 &&
            w.highlighted_edge_count() == 1,
        "#313 highlights Scarlett <-> Thalassa 1-hop path");
  const QImage path_grab = w.grab().toImage();
  check(image_not_blank(path_grab), "#313 highlighted path renders cleanly");

  rp::dashboard::atlas_graph::PathFindOptions dec_opts;
  dec_opts.decided_only = true;
  const auto no_dec_path = rp::dashboard::atlas_graph::find_shortest_paths(
      w.index(), "childhood_friend", "vaelen", dec_opts);
  w.set_highlighted_paths(no_dec_path);
  app.processEvents();
  check(w.has_highlighted_paths() && !w.highlighted_paths().found &&
            w.highlighted_node_count() == 2 && w.highlighted_edge_count() == 0,
        "#313 decided-only no-path highlights zero edges (never infers one)");

  w.clear_highlighted_paths();
  app.processEvents();
  check(!w.has_highlighted_paths() && w.highlighted_edge_count() == 0,
        "#313 clear_highlighted_paths resets overlay");

  if (g_failures == 0) {
    std::cout << "ATLAS GRAPH GUI SMOKE PASS\n";
  }
  return g_failures == 0 ? 0 : 1;
}
