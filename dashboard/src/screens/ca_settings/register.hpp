#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_settings {

// Creates the Settings screen ("ca-settings", lane S3).
std::unique_ptr<rp::dashboard::Screen> create_ca_settings_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_settings
