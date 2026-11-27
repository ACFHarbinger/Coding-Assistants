#include "register.hpp"

#include "economy_screen.hpp"

namespace rp::desk::economy {

std::unique_ptr<rp::desk::Screen> create_economy_screen(QWidget* parent) {
  return std::make_unique<EconomyScreen>(parent);
}

rp::desk::ScreenFactory economy_screen_factory() {
  return [](QWidget* parent) { return create_economy_screen(parent); };
}

}  // namespace rp::desk::economy
