// Offscreen smoke test for the ca-memory screen and its graph view. No server and no API
// client: replies are fed straight to the widget.

#include <QApplication>
#include <QTest>

#include <iostream>
#include <string>

#include "core/theme.hpp"
#include "screens/ca_memory/ca_memory_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

using namespace rp::dashboard::agents;

memory::Memory record(const std::string& id, const std::string& title, int hops = -1, bool stale = false) {
  memory::Memory m;
  m.id = id;
  m.title = title;
  m.body = title + " body";
  m.tier = "episodic";
  m.scope = "global";
  m.agent_id = "claude";
  m.tags = {"tag"};
  m.created_at = m.updated_at = "2026-12-11T10:00:00Z";
  m.hops = hops;
  m.stale = stale;
  return m;
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  CaMemoryScreen screen(nullptr);
  check(screen.descriptor().id == "ca-memory", "screen id is ca-memory");
  check(screen.descriptor().group == "Agents", "screen sits in the Agents group");
  screen.attach(rp::dashboard::ScreenContext{});
  screen.on_activated({"ca-memory", {{"mode", "hybrid"}, {"view", "graph"}}});

  CaMemoryWidget* w = screen.memory_widget();
  w->resize(1100, 720);
  w->show();
  app.processEvents();
  check(w->search_mode() == memory::SearchMode::kHybrid, "mode param selects hybrid");
  check(w->tabs()->currentIndex() == CaMemoryWidget::kGraphTab, "view param opens the graph tab");
  check(w->tabs()->count() == 3, "detail, links and graph tabs");
  check(w->graph_view()->node_items() == 0, "no graph before a memory is chosen");
  check(!w->delete_button()->isEnabled(), "actions disabled with nothing selected");

  w->tier_box()->setCurrentIndex(2);  // episodic
  w->scope_box()->setCurrentIndex(1);  // global
  const memory::Filters f = w->filters();
  check(f.tier == "episodic" && f.scope == "global" && !f.include_stale, "filters read from the bar");

  auto scored = record("a", "Checkout retry");
  scored.has_score = true;
  scored.score = 0.42;
  w->show_results({scored, record("b", "Payment options"), record("c", "Old note", -1, true)});
  check(w->result_tree()->topLevelItemCount() == 3, "results listed");
  check(w->result_tree()->topLevelItem(0)->text(3) == "0.42", "score column");
  check(!w->result_tree()->isColumnHidden(3), "score column shown for search hits");
  check(w->result_tree()->topLevelItem(2)->text(1) == "episodic (stale)", "stale flagged");

  w->result_tree()->setCurrentItem(w->result_tree()->topLevelItem(0));
  app.processEvents();
  check(w->current_id() == "a", "selecting a row selects the memory");
  check(w->detail_title()->text() == "Checkout retry", "detail title");
  check(w->detail_body()->toPlainText() == "Checkout retry body", "detail body");
  check(w->delete_button()->isEnabled() && w->stale_button()->text() == "Mark stale", "actions enabled");

  w->show_links("a", {{"l1", "a", "b", "agrees", "human", "2026-12-11T10:00:00Z"},
                      {"l2", "d", "a", "", "system:auto-link", "2026-12-11T09:00:00Z"}});
  check(w->link_tree()->topLevelItemCount() == 2, "links listed");
  check(w->link_tree()->topLevelItem(0)->text(0) == "->" && w->link_tree()->topLevelItem(0)->text(2) == "Payment options",
        "outgoing link names the known memory");
  check(w->link_tree()->topLevelItem(1)->text(0) == "<-" && w->link_tree()->topLevelItem(1)->text(1) == "related" &&
            w->link_tree()->topLevelItem(1)->text(2) == "d",
        "incoming link with no relation; unknown memory shows its id");
  check(w->tabs()->tabText(CaMemoryWidget::kLinksTab) == "Links (2)", "links tab counts");
  w->show_links("zzz", {});
  check(w->link_tree()->topLevelItemCount() == 2, "a late reply for another memory is ignored");

  memory::Graph graph;
  graph.memory_id = "a";
  graph.depth = 2;
  graph.nodes = {record("a", "Checkout retry", 0), record("b", "Payment options", 1), record("d", "Deploy notes", 1),
                 record("e", "Far away", 2)};
  graph.links = {{"l1", "a", "b", "agrees", "human", "t"}, {"l3", "a", "b", "", "system:auto-link", "t"},
                 {"l2", "d", "a", "", "human", "t"}, {"l4", "e", "d", "cites", "human", "t"}};
  graph.total_nodes = 7;
  graph.node_limit = 4;
  graph.truncated = true;
  w->show_graph(graph);
  app.processEvents();
  MemoryGraphView* view = w->graph_view();
  check(view->node_items() == 4, "four nodes drawn");
  check(view->edge_items() == 3, "parallel links drawn as one edge");
  check(view->visible_edge_labels() >= 1, "relation labels shown where they fit");
  check(w->graph_summary()->text().contains("nearest 4 of 7"), "the cut is reported");

  // Click node e: it becomes the current memory and shows its detail from the graph reply.
  const QPoint at = view->mapFromScene(view->node_position("e"));
  QTest::mouseClick(view->viewport(), Qt::LeftButton, Qt::NoModifier, at);
  app.processEvents();
  check(w->current_id() == "e" && view->selected() == "e", "clicking a node selects it");
  check(w->detail_title()->text() == "Far away", "detail from the graph node");
  check(view->node_at(view->node_position("b")) == "b", "node lookup by position");

  // Theme: the view repaints from the window's theme_id.
  w->setProperty("theme_id", QStringLiteral("parchment"));
  w->setStyleSheet(QStringLiteral("QWidget{}"));
  app.processEvents();
  check(view->backgroundBrush().color() == QColor(QString::fromLatin1(rp::dashboard::palette_for("parchment").bg_input)),
        "graph background follows the theme");

  w->show_results({record("z", "Unscored")});
  check(w->result_tree()->isColumnHidden(3), "score column hidden for a plain list");
  w->show_results({});
  check(w->status_strip()->state() == rp::dashboard::common::ScreenStatusStrip::State::Empty, "empty state");

  const auto cmds = screen.commands();
  check(cmds.size() == 2 && cmds[1].id == "ca-memory.graph", "palette commands");

  if (g_failures == 0) {
    std::cout << "ca_memory_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_memory_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
