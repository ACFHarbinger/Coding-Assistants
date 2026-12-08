#include "register.hpp"

#include "overview_screen.hpp"

namespace rp::dashboard::overview {

std::unique_ptr<rp::dashboard::Screen> create_overview_screen(QWidget* parent) {
  return std::make_unique<OverviewScreen>(parent);
}

}  // namespace rp::dashboard::overview
