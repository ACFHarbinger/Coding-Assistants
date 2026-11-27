#include "register.hpp"
#include "media_screen.hpp"

namespace rp::desk::media {

#if RP_MEDIA_HAS_CORE_SCREEN
std::unique_ptr<rp::desk::Screen> create_media_screen(QWidget* parent) {
    return std::make_unique<MediaScreen>(parent);
}
#else
std::unique_ptr<rp::desk::Screen> create_media_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::desk::media
