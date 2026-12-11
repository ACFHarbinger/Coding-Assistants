#include "register.hpp"

#include "report_screen.hpp"

namespace rp::dashboard::report {

std::unique_ptr<rp::dashboard::Screen> create_report_screen(QWidget* parent) {
  return std::make_unique<ReportScreen>(parent);
}

}  // namespace rp::dashboard::report
