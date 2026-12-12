#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::agents {

// Creates the Agents Home screen ("ca-home", lane P3).
std::unique_ptr<rp::dashboard::Screen> create_ca_home_screen(QWidget* parent);

}  // namespace rp::dashboard::agents
