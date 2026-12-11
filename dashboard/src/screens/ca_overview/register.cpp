#include "register.hpp"

#include "ca_overview_screen.hpp"

namespace rp::dashboard::ca_overview_ops {

std::unique_ptr<rp::dashboard::Screen> create_ca_overview_screen(QWidget* parent) {
  return std::make_unique<CaOverviewScreen>(parent);
}

}  // namespace rp::dashboard::ca_overview_ops
