#pragma once

#include <memory>

class QWidget;

namespace rp::desk {
class Screen;
}

namespace rp::desk::curate {

std::unique_ptr<rp::desk::Screen> create_curate_screen(QWidget* parent = nullptr);

}  // namespace rp::desk::curate
