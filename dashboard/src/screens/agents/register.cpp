#include "register.hpp"

#include "ca_home_screen.hpp"

namespace rp::dashboard::agents {

std::unique_ptr<rp::dashboard::Screen> create_ca_home_screen(QWidget* parent) {
  return std::make_unique<CaHomeScreen>(parent);
}

}  // namespace rp::dashboard::agents
