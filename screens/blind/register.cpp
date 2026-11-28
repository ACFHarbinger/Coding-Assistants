#include "register.hpp"

#include "blind_screen.hpp"

namespace rp::dashboard::blind {

std::unique_ptr<rp::dashboard::Screen> create_blind_screen(QWidget* parent) {
  return std::make_unique<BlindScreen>(parent);
}

rp::dashboard::ScreenFactory blind_screen_factory() {
  return [](QWidget* parent) { return create_blind_screen(parent); };
}

}  // namespace rp::dashboard::blind
