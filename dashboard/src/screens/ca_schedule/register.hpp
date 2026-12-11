#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_schedule {

// Creates the Schedule screen ("ca-schedule", lane S2).
std::unique_ptr<rp::dashboard::Screen> create_ca_schedule_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_schedule
