#include <QApplication>
#include <QEventLoop>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include "dashboard/util/isolated_settings.hpp"

#include "overview_screen.hpp"
#include "register.hpp"

using namespace rp::dashboard::overview;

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

  auto screen = create_overview_screen();
  expect(screen != nullptr && screen->descriptor().id == "overview", "OverviewScreen registered");

  auto* widget = dynamic_cast<OverviewWidget*>(screen->widget());
  expect(widget != nullptr, "OverviewWidget cast");
  widget->resize(960, 640);

  OverviewData sample;
  sample.jobs = {3, 1, 4, 2};
  sample.sets = 2;
  sample.drafts = 5;
  sample.prompts = 8;
  sample.pipeline.push_back({"style", "Style block", "ready", "OK"});
  widget->set_overview_data(sample);
  expect(widget->data().jobs.total() == 10, "overview data applied");
  expect(widget->quick_jump_count() >= 8, "home strip renders quick jumps");
  expect(widget->keyboard_hint_text().contains("Ctrl+K"), "home keyboard hint visible");

  if (const char* port_env = std::getenv("RP_OVERVIEW_LIVE_PORT"); port_env && *port_env) {
    widget->set_control_endpoint(QString("http://127.0.0.1:%1").arg(port_env));
    QEventLoop loop;
    bool ok = false;
    QObject::connect(widget, &OverviewWidget::overview_loaded, &loop, [&](int, int steps) {
      ok = (steps >= 4);
      loop.quit();
    });
    QTimer::singleShot(3000, &loop, &QEventLoop::quit);
    widget->reload();
    loop.exec();
    expect(ok, "OverviewWidget::reload() loaded live /overview");
  }

  std::cout << "overview_gui_smoke_test: ALL PASS\n";
  return 0;
}
