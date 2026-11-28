#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::inspect {

std::unique_ptr<rp::dashboard::Screen> create_inspect_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::inspect
