#include "register.hpp"
#include "studio_screen.hpp"

namespace rp::dashboard::studio {

#if RP_STUDIO_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_studio_screen(QWidget* parent) {
    return std::make_unique<StudioScreen>(parent);
}
#else
std::unique_ptr<rp::dashboard::Screen> create_studio_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::dashboard::studio
