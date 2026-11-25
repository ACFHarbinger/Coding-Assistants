#pragma once

#include <memory>

class QWidget;

namespace rp::desk {
class Screen;
}

namespace rp::desk::media {

std::unique_ptr<rp::desk::Screen> create_media_screen(QWidget* parent = nullptr);

}  // namespace rp::desk::media
