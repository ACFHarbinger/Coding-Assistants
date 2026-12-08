#include "register.hpp"
#include "inspect_screen.hpp"

namespace rp::dashboard::inspect {

std::unique_ptr<rp::dashboard::Screen> create_inspect_screen(QWidget* parent) {
    return std::make_unique<InspectScreen>(parent);
}

}  // namespace rp::dashboard::inspect
