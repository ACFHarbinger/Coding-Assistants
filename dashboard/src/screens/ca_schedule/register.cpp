#include "register.hpp"

#include "ca_schedule_screen.hpp"

namespace rp::dashboard::ca_schedule {

std::unique_ptr<rp::dashboard::Screen> create_ca_schedule_screen(QWidget* parent) {
  return std::make_unique<CaScheduleScreen>(parent);
}

}  // namespace rp::dashboard::ca_schedule
