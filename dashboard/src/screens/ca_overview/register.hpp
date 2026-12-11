#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_overview_ops {

// Creates the Overview screen ("ca-overview", lane S2).
std::unique_ptr<rp::dashboard::Screen> create_ca_overview_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_overview_ops
