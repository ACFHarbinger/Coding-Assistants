#include <QApplication>
#include <QImage>
#include <QKeyEvent>
#include <QLabel>
#include <QMouseEvent>

#include <clocale>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>

#include "dashboard/util/isolated_settings.hpp"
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

  w.set_search_query({});
  w.set_undecided_only(false);
  w.fit_to_window();
  app.processEvents();
  const double fitted_zoom = w.zoom();
  const QString fitted_text = w.zoom_readout();
  check(fitted_text.endsWith(QLatin1Char('x')), "zoom readout ends with x");
  check(fitted_text == QString::fromStdString(rp::dashboard::atlas_graph::format_zoom_readout(fitted_zoom)),
        "zoom readout matches the fitted zoom");
  auto* zoom_lbl = w.findChild<QLabel*>(QStringLiteral("atlasGraphZoomReadout"));
  check(zoom_lbl && zoom_lbl->isVisible() && zoom_lbl->text() == fitted_text,
        "zoom label is visible and shows the readout");
  auto* hover_lbl = w.findChild<QLabel*>(QStringLiteral("atlasGraphHoverReadout"));
  check(hover_lbl && hover_lbl->isVisible() && hover_lbl->text() == QStringLiteral("Hover a node"),
        "hover readout invites a node before the pointer is over one");

  w.setFocus(Qt::OtherFocusReason);
  QKeyEvent zoom_in_key(QEvent::KeyPress, Qt::Key_Equal, Qt::NoModifier);
  QApplication::sendEvent(&w, &zoom_in_key);
  app.processEvents();
  const double zoomed = w.zoom();
  check(zoomed > fitted_zoom + 0.01, "+ zooms in");
  check(w.zoom_readout() != fitted_text, "zoom label updates after +");

  QKeyEvent zoom_out_key(QEvent::KeyPress, Qt::Key_Minus, Qt::NoModifier);
  QApplication::sendEvent(&w, &zoom_out_key);
  app.processEvents();
  check(w.zoom() < zoomed - 0.01, "- zooms back out");

  const double pan_before = w.pan().x();
  QKeyEvent pan_key(QEvent::KeyPress, Qt::Key_Right, Qt::NoModifier);
  QApplication::sendEvent(&w, &pan_key);
  app.processEvents();
  check(w.pan().x() > pan_before + 20.0, "right arrow pans the graph");

  QKeyEvent fit_key(QEvent::KeyPress, Qt::Key_Home, Qt::NoModifier);
  QApplication::sendEvent(&w, &fit_key);
  app.processEvents();
  check(std::abs(w.zoom() - fitted_zoom) < 1e-6, "Home fits the graph");
  check(w.zoom_readout() == fitted_text, "fit restores the zoom readout");

  w.zoom_in();
  QKeyEvent zero_key(QEvent::KeyPress, Qt::Key_0, Qt::NoModifier);
  QApplication::sendEvent(&w, &zero_key);
  app.processEvents();
  check(std::abs(w.zoom() - fitted_zoom) < 1e-6, "0 fits the graph");

  w.set_selected_entity(QStringLiteral("charlotte"));
  check(w.selected_entity() == QStringLiteral("charlotte"), "charlotte selected before Esc");
  QKeyEvent esc_key(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
  QApplication::sendEvent(&w, &esc_key);
  app.processEvents();
  check(w.selected_entity().isEmpty(), "Escape clears the selection");

  const auto* hover_ch = rp::dashboard::atlas_graph::find_layout_node(w.layout(), "charlotte");
  check(hover_ch != nullptr, "charlotte still in the layout for hover");
  if (hover_ch) {
    const QPointF local(hover_ch->x * w.zoom() + w.pan().x(), hover_ch->y * w.zoom() + w.pan().y());
    QMouseEvent move(QEvent::MouseMove, local, w.mapToGlobal(local), Qt::NoButton, Qt::NoButton,
                     Qt::NoModifier);
    QApplication::sendEvent(&w, &move);
    app.processEvents();
    check(w.hover_name() == QStringLiteral("Charlotte"), "hovering Charlotte shows her name");
    check(hover_lbl && hover_lbl->text() == QStringLiteral("Charlotte"),
          "hover readout shows Charlotte");
  }

  if (g_failures == 0) {
    std::cout << "ATLAS GRAPH GUI SMOKE PASS\n";
  }
  return g_failures == 0 ? 0 : 1;
}
