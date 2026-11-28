// Offscreen GUI smoke for the native Blind screen (#230).

#include <QApplication>
#include <iostream>

#include "../register.hpp"
#include "../blind_screen.hpp"

int main(int argc, char* argv[]) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::blind::create_blind_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "blind", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");
  if (failures == 0) std::cout << "blind_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
