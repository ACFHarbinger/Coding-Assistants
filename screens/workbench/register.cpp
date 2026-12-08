#include "dashboard/screens/workbench/register.hpp"

#include "dashboard/screens/workbench/workbench_widget.hpp"

namespace rp::dashboard::workbench {

std::unique_ptr<rp::dashboard::Screen> create_workbench_screen(QWidget* parent) {
  return std::make_unique<WorkbenchScreen>(parent);
}

}  // namespace rp::dashboard::workbench
