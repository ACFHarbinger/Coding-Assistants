#include "register.hpp"
#include "media_screen.hpp"

namespace rp::dashboard::media {

std::unique_ptr<rp::dashboard::Screen> create_media_screen(QWidget* parent) {
    return std::make_unique<MediaScreen>(parent);
}

}  // namespace rp::dashboard::media
