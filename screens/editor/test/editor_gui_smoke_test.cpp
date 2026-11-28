// Offscreen GUI smoke for the native Editor screen (#230).

#include <QApplication>
#include <iostream>

#include "../register.hpp"
#include "../editor_screen.hpp"

int main(int argc, char* argv[]) {
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::editor::create_editor_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "editor", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");
  if (failures == 0) std::cout << "editor_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
