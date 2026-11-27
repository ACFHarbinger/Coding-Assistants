#include "register.hpp"
#include "curate_screen.hpp"

namespace rp::desk::curate {

#if RP_CURATE_HAS_CORE_SCREEN
std::unique_ptr<rp::desk::Screen> create_curate_screen(QWidget* parent) {
    return std::make_unique<CurateScreen>(parent);
}
#else
std::unique_ptr<rp::desk::Screen> create_curate_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::desk::curate
