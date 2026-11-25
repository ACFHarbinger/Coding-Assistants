#pragma once

#include <memory>

class QWidget;

namespace rp::desk {
class Screen;
}

namespace rp::desk::inspect {

std::unique_ptr<rp::desk::Screen> create_inspect_screen(QWidget* parent = nullptr);

}  // namespace rp::desk::inspect
