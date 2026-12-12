#pragma once

#include <memory>

class QWidget;

namespace rp::dashboard {
class Screen;
}

namespace rp::dashboard::ca_tasks {

// Creates the Tasks screen ("ca-tasks", lane S2).
std::unique_ptr<rp::dashboard::Screen> create_ca_tasks_screen(QWidget* parent);

}  // namespace rp::dashboard::ca_tasks
