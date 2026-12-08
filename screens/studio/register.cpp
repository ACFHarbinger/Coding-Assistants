#include "register.hpp"
#include "studio_screen.hpp"

namespace rp::dashboard::studio {

std::unique_ptr<rp::dashboard::Screen> create_studio_screen(QWidget* parent) {
    return std::make_unique<StudioScreen>(parent);
}

}  // namespace rp::dashboard::studio
