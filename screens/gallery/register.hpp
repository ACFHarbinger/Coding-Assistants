#pragma once

#include <memory>

class QWidget;

namespace rp::desk {
class Screen;
}

namespace rp::desk::gallery {

std::unique_ptr<rp::desk::Screen> create_gallery_screen(QWidget* parent = nullptr);

}  // namespace rp::desk::gallery
