#include "register.hpp"

#include "tasks_screen.hpp"

namespace rp::dashboard::tasks {

std::unique_ptr<rp::dashboard::Screen> create_tasks_screen(QWidget* parent) {
  return std::make_unique<TasksScreen>(parent);
}

}  // namespace rp::dashboard::tasks
