#include "stitch_screen.hpp"
#include "workspace_screen.hpp"

#include <memory>

namespace rp::desk::stitch {

#if RP_DESK_HAS_CORE_SCREEN
std::unique_ptr<rp::desk::Screen> create_stitch_screen(QWidget* /*parent*/) {
    return std::make_unique<StitchScreen>();
}
#endif

#if RP_DESK_WS_HAS_CORE_SCREEN
std::unique_ptr<rp::desk::Screen> create_stitch_workspace_screen(QWidget* /*parent*/) {
    return std::make_unique<StitchWorkspaceScreen>();
}
#endif

}  // namespace rp::desk::stitch
