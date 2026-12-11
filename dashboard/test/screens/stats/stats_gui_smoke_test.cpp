// Offscreen GUI smoke for the native Stats screen (#230).

#include <QApplication>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/stats/register.hpp"
#include "screens/stats/stats_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::stats::create_stats_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "stats", "descriptor id");
  check(screen->widget() != nullptr, "widget exists");

  auto* widget = static_cast<rp::dashboard::stats::StatsWidget*>(screen->widget());
  rp::dashboard::stats::StatsReport r;
  r.runs = 2;
  r.wins = 2;
  r.win_rate = 1.0;
  r.fights = 9;
  r.events = 30;
  r.source = "smoke";
  r.cards.push_back({"strike", 3});
  widget->set_report(r);
  check(widget->report().runs == 2, "model round-trip");

  if (failures == 0) std::cout << "stats_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
