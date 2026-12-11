#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_board {

// Creates the Board screen ("ca-board", lane S2).
std::unique_ptr<rp::dashboard::Screen> create_ca_board_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_board
