#include "register.hpp"

#include "ca_tasks_screen.hpp"

namespace rp::dashboard::ca_tasks {

std::unique_ptr<rp::dashboard::Screen> create_ca_tasks_screen(QWidget* parent) {
  return std::make_unique<CaTasksScreen>(parent);
}

}  // namespace rp::dashboard::ca_tasks
