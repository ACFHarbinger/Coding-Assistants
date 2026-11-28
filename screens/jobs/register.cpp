#include "register.hpp"

#include "jobs_screen.hpp"

namespace rp::dashboard::jobs {

std::unique_ptr<rp::dashboard::Screen> create_jobs_screen(QWidget* parent) {
  return std::make_unique<JobQueueScreen>(parent);
}

rp::dashboard::ScreenFactory jobs_screen_factory() {
  return [](QWidget* parent) { return create_jobs_screen(parent); };
}

}  // namespace rp::dashboard::jobs
