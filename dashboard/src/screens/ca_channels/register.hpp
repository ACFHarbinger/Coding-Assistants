#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_channels {

// Creates the Channels screen ("ca-channels", lane S2).
std::unique_ptr<rp::dashboard::Screen> create_ca_channels_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_channels
