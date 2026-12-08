#include "register.hpp"

#include "blind_screen.hpp"

namespace rp::dashboard::blind {

std::unique_ptr<rp::dashboard::Screen> create_blind_screen(QWidget* parent) {
  return std::make_unique<BlindScreen>(parent);
}

}  // namespace rp::dashboard::blind
