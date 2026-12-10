// Offscreen smoke test for the ca-home screen: layout, the planned-screens list, and
// how each kind of /health reply renders. No server and no API client: replies are
// fed straight to show_health().

#include <QApplication>
#include <QTreeWidget>

#include <iostream>
#include <string>

#include "screens/agents/ca_home_screen.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::agents;

  CaHomeScreen screen(nullptr);
  check(screen.descriptor().id == "ca-home", "screen id is ca-home");
  check(screen.descriptor().group == "Agents", "screen sits in the Agents group");
  screen.attach(rp::dashboard::ScreenContext{});  // no API client: refresh is a no-op
  screen.on_activated({"ca-home", {}});

  CaHomeWidget* w = screen.home_widget();
  w->resize(900, 640);
  w->show();
  app.processEvents();
  check(w->health_label()->text() == "Not checked yet", "no request without an API client");
  check(w->planned_tree()->topLevelItemCount() == 13, "13 planned screens listed");
  check(w->planned_tree()->topLevelItem(0)->text(1) == "ca-chat", "first planned screen is ca-chat");

  w->show_health(describe_health(200, R"({"ok": true, "service": "ca-control"})", ""));
  check(w->health_label()->text() == "CA control is online", "online headline");
  check(w->health_table()->rowCount() == 2, "two /health fields shown");

  w->show_health(describe_health(200, R"({"ok": true, "service": "rogue-play-dashboard"})", ""));
  check(w->health_label()->text().contains("other than CA control"), "Rogue Play reply flagged");

  w->show_health(describe_health(0, "", "Connection refused"));
  check(w->health_label()->text().contains("not reachable"), "unreachable headline");
  check(w->health_table()->rowCount() == 0, "no fields when unreachable");

  const auto cmds = screen.commands();
  check(cmds.size() == 1 && cmds[0].id == "ca-home.refresh", "one palette command (refresh)");

  if (g_failures == 0) {
    std::cout << "ca_home_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_home_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
