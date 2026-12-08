#include <QApplication>
#include <QEventLoop>
#include <QRegularExpression>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include "support/isolated_settings.hpp"

#include "screens/overview/overview_screen.hpp"
#include "screens/overview/register.hpp"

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

  expect(widget->last_updated_text() == QString::fromUtf8("Last updated: —"),
         "initial last-updated placeholder shown before first data load");
  expect(!widget->is_pending_card_emphasized(), "pending card neutral at 0");
  expect(!widget->is_ready_card_emphasized(), "ready card neutral at 0");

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
  expect(QRegularExpression("^Last updated: \\d{2}:\\d{2}:\\d{2}$")
             .match(widget->last_updated_text())
             .hasMatch(),
         "last-updated label updated to HH:MM:SS on set_overview_data");
  expect(widget->is_pending_card_emphasized(), "pending card emphasized when > 0");
  expect(widget->is_ready_card_emphasized(), "ready card emphasized when > 0");
  expect(widget->minimumSizeHint().width() < 900,
         "OverviewWidget minimumSizeHint().width() stays comfortable (< 900 px)");

  OverviewData zero_actionable = sample;
  zero_actionable.jobs.pending = 0;
  zero_actionable.jobs.ready_for_batch = 0;
  widget->set_overview_data(zero_actionable);
  expect(!widget->is_pending_card_emphasized(), "pending card returns to neutral at 0");
  expect(!widget->is_ready_card_emphasized(), "ready card returns to neutral at 0");

  if (const char* port_env = std::getenv("RP_OVERVIEW_LIVE_PORT"); port_env && *port_env) {
    rp::dashboard::ApiClient live(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url(std::string("http://127.0.0.1:") + port_env).url, {}});
    widget->set_api_client(&live);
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
