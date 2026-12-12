#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_terminals {

// Creates the Terminals screen ("ca-terminals", lane S4).
std::unique_ptr<rp::dashboard::Screen> create_ca_terminals_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_terminals
