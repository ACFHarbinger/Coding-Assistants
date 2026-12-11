#include "register.hpp"

#include "ca_ops_screen.hpp"

namespace rp::dashboard::ca_overview_ops {

std::unique_ptr<rp::dashboard::Screen> create_ca_ops_screen(QWidget* parent) {
  return std::make_unique<CaOpsScreen>(parent);
}

}  // namespace rp::dashboard::ca_overview_ops
