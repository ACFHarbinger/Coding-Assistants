#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::media {

std::unique_ptr<rp::dashboard::Screen> create_media_screen(QWidget* parent = nullptr);

}  // namespace rp::dashboard::media
