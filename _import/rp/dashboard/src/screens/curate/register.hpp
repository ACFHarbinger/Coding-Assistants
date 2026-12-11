#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::curate {

std::unique_ptr<rp::dashboard::Screen> create_curate_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::curate
