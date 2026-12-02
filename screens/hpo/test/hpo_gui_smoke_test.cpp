#include <QApplication>

#include <cstdlib>
#include <iostream>

#include "dashboard/util/isolated_settings.hpp"
#include "hpo_screen.hpp"
#include "register.hpp"

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  auto screen = rp::dashboard::hpo::create_hpo_screen();
  expect(screen != nullptr && screen->descriptor().id == "hpo", "HPO screen id");
  expect(screen->widget() != nullptr, "HPO widget");
  screen->widget()->resize(960, 640);
  return 0;
}
