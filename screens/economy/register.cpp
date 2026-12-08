#include "register.hpp"

#include "economy_screen.hpp"

namespace rp::dashboard::economy {

std::unique_ptr<rp::dashboard::Screen> create_economy_screen(QWidget* parent) {
  return std::make_unique<EconomyScreen>(parent);
}

}  // namespace rp::dashboard::economy
