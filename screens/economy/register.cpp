#include "register.hpp"

#include "economy_screen.hpp"

namespace rp::dashboard::economy {

std::unique_ptr<rp::dashboard::Screen> create_economy_screen(QWidget* parent) {
  return std::make_unique<EconomyScreen>(parent);
}

rp::dashboard::ScreenFactory economy_screen_factory() {
  return [](QWidget* parent) { return create_economy_screen(parent); };
}

}  // namespace rp::dashboard::economy
