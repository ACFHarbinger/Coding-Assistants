#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::studio {

std::unique_ptr<rp::dashboard::Screen> create_studio_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::studio
