#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::agents {

// Creates the Memory screen ("ca-memory", lane S1).
std::unique_ptr<rp::dashboard::Screen> create_ca_memory_screen(QWidget* parent);

}  // namespace rp::dashboard::agents
