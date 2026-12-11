#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_screens {

// Creates the Operations screen ("ca-ops", lane S2).
std::unique_ptr<rp::dashboard::Screen> create_ca_ops_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_screens
