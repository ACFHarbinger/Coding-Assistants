#include "register.hpp"

#include "report_screen.hpp"

namespace rp::desk::report {

std::unique_ptr<rp::desk::Screen> create_report_screen(QWidget* parent) {
  return std::make_unique<ReportScreen>(parent);
}

rp::desk::ScreenFactory report_screen_factory() {
  return [](QWidget* parent) { return create_report_screen(parent); };
}

}  // namespace rp::desk::report
