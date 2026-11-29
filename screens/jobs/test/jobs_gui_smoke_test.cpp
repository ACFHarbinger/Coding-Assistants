#include <QApplication>
#include <QEventLoop>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include "dashboard/testutil/isolated_settings.hpp"

#include "jobs_screen.hpp"
#include "register.hpp"

using namespace rp::dashboard::jobs;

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

  auto screen = create_jobs_screen();
  expect(screen != nullptr && screen->descriptor().id == "jobs", "JobQueueScreen registered");

  auto* widget = dynamic_cast<JobQueueWidget*>(screen->widget());
  expect(widget != nullptr, "JobQueueWidget cast");
  widget->resize(1024, 680);

  widget->set_workflows({"character_lock.v1"});
  JobRecord j;
  j.id = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
  j.workflow = "character_lock.v1";
  j.asset_id = "smoke.asset";
  j.seed = 42;
  j.status = "pending";
  widget->set_jobs({j});
  widget->select_job(j.id);
  expect(widget->selected_job_id() == j.id, "job selected");

  if (const char* port_env = std::getenv("RP_JOBS_LIVE_PORT"); port_env && *port_env) {
    widget->set_control_endpoint(QString("http://127.0.0.1:%1").arg(port_env));
    QEventLoop loop;
    bool wf_ok = false;
    bool jobs_ok = false;
    QObject::connect(widget, &JobQueueWidget::workflows_loaded, &loop, [&](int count) {
      wf_ok = (count >= 1);
      if (wf_ok && jobs_ok) loop.quit();
    });
    QObject::connect(widget, &JobQueueWidget::jobs_loaded, &loop, [&](int) {
      jobs_ok = true;
      if (wf_ok && jobs_ok) loop.quit();
    });
    QTimer::singleShot(3000, &loop, &QEventLoop::quit);
    widget->reload();
    loop.exec();
    expect(wf_ok && jobs_ok, "JobQueueWidget::reload() loaded live /workflows & /jobs");
  }

  std::cout << "jobs_gui_smoke_test: ALL PASS\n";
  return 0;
}
