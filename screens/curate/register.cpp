#include "register.hpp"
#include "curate_screen.hpp"

namespace rp::dashboard::curate {

std::unique_ptr<rp::dashboard::Screen> create_curate_screen(QWidget* parent) {
    return std::make_unique<CurateScreen>(parent);
}

}  // namespace rp::dashboard::curate
