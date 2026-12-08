// Offscreen GUI smoke for the native Agent Bus screen.

#include <QApplication>
#include <iostream>

#include "support/isolated_settings.hpp"
#include "screens/bus/bus_screen.hpp"
#include "screens/bus/register.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::bus::create_bus_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "bus", "descriptor id");
  check(screen->descriptor().group == "Command & Telemetry", "descriptor group");
  check(screen->widget() != nullptr, "widget exists");

  auto* widget = dynamic_cast<rp::dashboard::bus::BusWidget*>(screen->widget());
  check(widget != nullptr, "widget type");
  if (widget) {
    check(widget->refresh_button() && widget->refresh_button()->text() == "Refresh", "refresh button");
    check(widget->claims_table()->rowCount() == 0, "empty before load");

    rp::dashboard::bus::Report report;
    report.bus_path_name = "AGENT_BUS.md";
    report.posts = 12;
    rp::dashboard::bus::Claim fresh;
    fresh.agent = "claude";
    fresh.title = "Lane 6";
    fresh.ts = "2026-12-02T11:00";
    fresh.age_minutes = 30;
    rp::dashboard::bus::Claim old = fresh;
    old.agent = "rogueplay";
    old.title = "_agent_x";
    old.gpu_slot_ids = {0};
    old.age_minutes = 300;
    old.stale = true;
    report.open_claims = {fresh, old};
    report.stale = {old};
    rp::dashboard::bus::GpuSlot held;
    held.slot = 0;
    held.held = true;
    held.holder = "rogueplay";
    held.stale = true;
    rp::dashboard::bus::GpuSlot free_slot;
    free_slot.slot = 1;
    report.gpu_slots = {held, free_slot};
    widget->set_report(report);

    check(widget->claims_table()->rowCount() == 2, "two claim rows");
    check(widget->gpu_table()->rowCount() == 2, "two slot rows");
    check(widget->gpu_table()->item(0, 1)->text() == "held", "slot 0 held");
    check(widget->gpu_table()->item(1, 1)->text() == "free", "slot 1 free");
    check(widget->claims_table()->item(1, 1)->text().contains("STALE"), "stale label");
    check(!widget->claims_table()->item(0, 1)->text().contains("STALE"), "fresh not stale");
    check(widget->claims_table()->item(1, 4)->background().color() !=
              widget->claims_table()->item(0, 4)->background().color(),
          "stale row highlighted");
    check(widget->summary_label()->text().contains("2 open claims, 1 stale"), "summary text");
  }
  if (failures == 0) std::cout << "bus_gui_smoke_test OK\n";
  return failures == 0 ? 0 : 1;
}
