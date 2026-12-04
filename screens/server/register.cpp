#include "register.hpp"

#include "server_screen.hpp"

namespace rp::dashboard::server {

std::unique_ptr<rp::dashboard::Screen> create_server_screen(
    QWidget* parent, std::shared_ptr<ServerControl> control) {
  return std::make_unique<ServerScreen>(parent, std::move(control));
}

}  // namespace rp::dashboard::server
