#include "register.hpp"

#include "report_screen.hpp"

namespace rp::dashboard::report {

std::unique_ptr<rp::dashboard::Screen> create_report_screen(QWidget* parent) {
  return std::make_unique<ReportScreen>(parent);
}

rp::dashboard::ScreenFactory report_screen_factory() {
  return [](QWidget* parent) { return create_report_screen(parent); };
}

}  // namespace rp::dashboard::report
