#include "register.hpp"
#include "studio_screen.hpp"

namespace rp::desk::studio {

#if RP_STUDIO_HAS_CORE_SCREEN
std::unique_ptr<rp::desk::Screen> create_studio_screen(QWidget* parent) {
    return std::make_unique<StudioScreen>(parent);
}
#else
std::unique_ptr<rp::desk::Screen> create_studio_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::desk::studio
