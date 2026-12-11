#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::gallery {

std::unique_ptr<rp::dashboard::Screen> create_gallery_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::gallery
