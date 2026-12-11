#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_orchestrate {

// Creates the Orchestrate screen ("ca-orchestrate", lane S3).
std::unique_ptr<rp::dashboard::Screen> create_ca_orchestrate_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_orchestrate
