#include "register.hpp"
#include "inspect_screen.hpp"

namespace rp::dashboard::inspect {

#if RP_INSPECT_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_inspect_screen(QWidget* parent) {
    return std::make_unique<InspectScreen>(parent);
}
#else
std::unique_ptr<rp::dashboard::Screen> create_inspect_screen(QWidget*) {
    return nullptr;
}
#endif

}  // namespace rp::dashboard::inspect
