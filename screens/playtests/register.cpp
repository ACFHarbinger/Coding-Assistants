#include "register.hpp"

#include "playtests_screen.hpp"

namespace rp::dashboard::playtests {

std::unique_ptr<rp::dashboard::Screen> create_playtests_screen(QWidget* parent) {
  return std::make_unique<PlaytestsScreen>(parent);
}

rp::dashboard::ScreenFactory playtests_screen_factory() {
  return [](QWidget* parent) { return create_playtests_screen(parent); };
}

}  // namespace rp::dashboard::playtests
