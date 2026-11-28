#include "stitch_screen.hpp"
#include "workspace_screen.hpp"

#include <memory>

namespace rp::dashboard::stitch {

#if RP_DASHBOARD_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_stitch_screen(QWidget* /*parent*/) {
    return std::make_unique<StitchScreen>();
}
#endif

#if RP_DASHBOARD_WS_HAS_CORE_SCREEN
std::unique_ptr<rp::dashboard::Screen> create_stitch_workspace_screen(QWidget* /*parent*/) {
    return std::make_unique<StitchWorkspaceScreen>();
}
#endif

}  // namespace rp::dashboard::stitch
