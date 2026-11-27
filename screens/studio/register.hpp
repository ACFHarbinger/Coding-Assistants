#pragma once

#include <memory>

class QWidget;

namespace rp::desk {
class Screen;
}

namespace rp::desk::studio {

std::unique_ptr<rp::desk::Screen> create_studio_screen(QWidget* parent = nullptr);

}  // namespace rp::desk::studio
