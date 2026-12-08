#include "register.hpp"
#include "gallery_screen.hpp"

namespace rp::dashboard::gallery {

std::unique_ptr<rp::dashboard::Screen> create_gallery_screen(QWidget* parent) {
    return std::make_unique<GalleryScreen>(parent);
}

}  // namespace rp::dashboard::gallery
