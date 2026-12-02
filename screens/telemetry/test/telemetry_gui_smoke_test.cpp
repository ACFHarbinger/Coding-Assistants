// Offscreen GUI smoke for the native Command Telemetry screen.

#include <QApplication>
#include <iostream>

#include "dashboard/util/isolated_settings.hpp"
#include "../register.hpp"
#include "../telemetry_screen.hpp"

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  qputenv("QT_QPA_PLATFORM", "offscreen");
  QApplication app(argc, argv);

  auto screen = rp::dashboard::telemetry::create_telemetry_screen();
  int failures = 0;
  auto check = [&](bool cond, const char* msg) {
    if (!cond) {
      std::cerr << "GUI SMOKE FAIL: " << msg << "\n";
      ++failures;
    }
  };
  check(screen->descriptor().id == "telemetry", "descriptor id");
  check(screen->descriptor().group == "Command & Telemetry", "descriptor group");
  check(screen->widget() != nullptr, "widget exists");

  auto* widget = dynamic_cast<rp::dashboard::telemetry::TelemetryWidget*>(screen->widget());
  check(widget != nullptr, "widget type");
  if (widget) {
    check(widget->refresh_button() && widget->refresh_button()->text() == "Refresh", "refresh button");
    check(widget->refresh_timer() && widget->refresh_timer()->isActive(), "live refresh timer on");

    rp::dashboard::telemetry::Snapshot snap;
    rp::dashboard::telemetry::GpuSlot held;
    held.index = 0;
    held.held = true;
    held.holder = "claude";
    snap.gpu_slots = {held};
    snap.open_claims = 2;
    snap.stale_claims = 1;
    rp::dashboard::telemetry::JobRow job;
    job.id = "abc";
    job.state = "running";
    job.progress = 0.5;
    snap.jobs = {job};
    rp::dashboard::telemetry::StudyRow study;
    study.name = "cast_ipa";
    study.trials = 30;
    study.has_best = true;
    study.best = 0.71;
    snap.studies = {study};
    snap.bench_dev = {0.72, 0.75};
    snap.bench_eval = {0.60};
    widget->set_snapshot(snap);

    check(widget->gpu_heat() != nullptr, "gpu heat widget");
    check(widget->jobs_sparkline()->values().size() == 1, "jobs sparkline got the point");
    check(widget->bench_dev_sparkline()->values().size() == 2, "bench dev sparkline");
    check(!widget->summary_label()->text().isEmpty(), "summary rendered");
    widget->resize(900, 600);
    widget->show();
    widget->repaint();
    check(true, "paint with data did not crash");
  }

  if (failures == 0) std::cout << "telemetry_gui_smoke_test: all passed\n";
  return failures == 0 ? 0 : 1;
}
