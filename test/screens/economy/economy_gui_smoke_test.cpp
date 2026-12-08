// Offscreen GUI smoke for the native Economy screen (#230).

#include <QApplication>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/economy/register.hpp"
#include "screens/economy/economy_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::economy::create_economy_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "economy", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");
  if (failures == 0) std::cout << "economy_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
