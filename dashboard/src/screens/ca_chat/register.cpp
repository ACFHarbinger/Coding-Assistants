#include "register.hpp"

#include "ca_chat_screen.hpp"

namespace rp::dashboard::agents {

std::unique_ptr<rp::dashboard::Screen> create_ca_chat_screen(QWidget* parent) {
  return std::make_unique<CaChatScreen>(parent);
}

}  // namespace rp::dashboard::agents
