// Offscreen GUI smoke for the native Report screen (#230).

#include <QApplication>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/report/register.hpp"
#include "screens/report/report_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::report::create_report_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "report", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");
  if (failures == 0) std::cout << "report_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
