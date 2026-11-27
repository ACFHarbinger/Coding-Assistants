#include "register.hpp"

#include "jobs_screen.hpp"

namespace rp::desk::jobs {

std::unique_ptr<rp::desk::Screen> create_jobs_screen(QWidget* parent) {
  return std::make_unique<JobQueueScreen>(parent);
}

rp::desk::ScreenFactory jobs_screen_factory() {
  return [](QWidget* parent) { return create_jobs_screen(parent); };
}

}  // namespace rp::desk::jobs
