#include "register.hpp"

#include "playtests_screen.hpp"

namespace rp::dashboard::playtests {

std::unique_ptr<rp::dashboard::Screen> create_playtests_screen(QWidget* parent) {
  return std::make_unique<PlaytestsScreen>(parent);
}

}  // namespace rp::dashboard::playtests
