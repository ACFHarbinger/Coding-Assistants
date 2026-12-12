#include "register.hpp"

#include "ca_board_screen.hpp"

namespace rp::dashboard::ca_board {

std::unique_ptr<rp::dashboard::Screen> create_ca_board_screen(QWidget* parent) {
  return std::make_unique<CaBoardScreen>(parent);
}

}  // namespace rp::dashboard::ca_board
