#include "register.hpp"

#include "research_screen.hpp"

#if defined(RP_RESEARCH_HAS_GRAPHS)
#include "dashboard/screens/research/graphs/research_graph_editor.hpp"
#endif

namespace rp::dashboard::research {

std::unique_ptr<rp::dashboard::Screen> create_research_screen(QWidget* parent) {
  auto screen = std::make_unique<ResearchScreen>(parent);
#if defined(RP_RESEARCH_HAS_GRAPHS)
  screen->set_graphs_widget(rp::dashboard::research_graphs::create_research_graph_editor(nullptr));
#endif
  return screen;
}

rp::dashboard::ScreenFactory research_screen_factory() {
  return [](QWidget* parent) { return create_research_screen(parent); };
}

}  // namespace rp::dashboard::research
