#include "register.hpp"

#include "overview_screen.hpp"

namespace rp::desk::overview {

std::unique_ptr<rp::desk::Screen> create_overview_screen(QWidget* parent) {
  return std::make_unique<OverviewScreen>(parent);
}

rp::desk::ScreenFactory overview_screen_factory() {
  return [](QWidget* parent) { return create_overview_screen(parent); };
}

}  // namespace rp::desk::overview
