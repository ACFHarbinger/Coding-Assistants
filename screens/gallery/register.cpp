#include "register.hpp"
#include "gallery_screen.hpp"

namespace rp::dashboard::gallery {

#if RP_GALLERY_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_gallery_screen(QWidget* parent) {
    return std::make_unique<GalleryScreen>(parent);
}
#else
std::unique_ptr<rp::dashboard::Screen> create_gallery_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::dashboard::gallery
