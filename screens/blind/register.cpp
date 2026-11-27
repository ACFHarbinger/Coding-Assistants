#include "register.hpp"

#include "blind_screen.hpp"

namespace rp::desk::blind {

std::unique_ptr<rp::desk::Screen> create_blind_screen(QWidget* parent) {
  return std::make_unique<BlindScreen>(parent);
}

rp::desk::ScreenFactory blind_screen_factory() {
  return [](QWidget* parent) { return create_blind_screen(parent); };
}

}  // namespace rp::desk::blind
