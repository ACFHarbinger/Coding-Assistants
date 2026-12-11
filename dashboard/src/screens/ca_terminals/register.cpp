#include "register.hpp"

#include "ca_terminals_screen.hpp"

namespace rp::dashboard::ca_terminals {

std::unique_ptr<rp::dashboard::Screen> create_ca_terminals_screen(QWidget* parent) {
  return std::make_unique<CaTerminalsScreen>(parent);
}

}  // namespace rp::dashboard::ca_terminals
