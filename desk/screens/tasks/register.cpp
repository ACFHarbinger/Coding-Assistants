#include "register.hpp"

#include "tasks_screen.hpp"

namespace rp::desk::tasks {

std::unique_ptr<rp::desk::Screen> create_tasks_screen(QWidget* parent) {
  return std::make_unique<TasksScreen>(parent);
}

rp::desk::ScreenFactory tasks_screen_factory() {
  return [](QWidget* parent) { return create_tasks_screen(parent); };
}

}  // namespace rp::desk::tasks
