#include "register.hpp"
#include "media_screen.hpp"

namespace rp::dashboard::media {

#if RP_MEDIA_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_media_screen(QWidget* parent) {
    return std::make_unique<MediaScreen>(parent);
}
#else
std::unique_ptr<rp::dashboard::Screen> create_media_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::dashboard::media
