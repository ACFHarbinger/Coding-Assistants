#include "register.hpp"

#include "research_screen.hpp"

namespace rp::dashboard::research {

std::unique_ptr<rp::dashboard::Screen> create_research_screen(QWidget* parent) {
  return std::make_unique<ResearchScreen>(parent);
}

rp::dashboard::ScreenFactory research_screen_factory() {
  return [](QWidget* parent) { return create_research_screen(parent); };
}

}  // namespace rp::dashboard::research
