#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::server {
class ServerControl;

// Creates the Server screen (TASKS lane 29) bound to the shell's ServerControl.
std::unique_ptr<rp::dashboard::Screen> create_server_screen(
    QWidget* parent, std::shared_ptr<ServerControl> control);

}  // namespace rp::dashboard::server
