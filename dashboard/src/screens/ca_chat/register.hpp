#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::agents {

// Creates the Chat screen ("ca-chat", lane S1).
std::unique_ptr<rp::dashboard::Screen> create_ca_chat_screen(QWidget* parent);

}  // namespace rp::dashboard::agents
