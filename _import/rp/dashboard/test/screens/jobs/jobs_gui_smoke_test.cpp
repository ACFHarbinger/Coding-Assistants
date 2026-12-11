#include <QApplication>
#include <QEventLoop>
#include <QFrame>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QTest>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include <string>
#include "support/isolated_settings.hpp"

#include "screens/jobs/jobs_screen.hpp"
#include "screens/jobs/register.hpp"

using namespace rp::dashboard::jobs;

namespace {

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

QFrame* status_strip(QWidget* widget) {
  for (auto* frame : widget->findChildren<QFrame*>()) {
    if (frame->objectName() == QLatin1String("screen_status_strip")) return frame;
  }
  return nullptr;
}

QString strip_text(QFrame* strip) {
  QString all;
  if (!strip) return all;
  for (auto* label : strip->findChildren<QLabel*>()) {
    all += label->text();
    all += QLatin1Char('\n');
  }
  return all;
}

QLineEdit* filter_edit(QWidget* widget) {
  for (auto* edit : widget->findChildren<QLineEdit*>()) {
    if (edit->placeholderText().contains(QStringLiteral("Filter jobs"), Qt::CaseInsensitive)) {
      return edit;
    }
  }
  return nullptr;
}

QLabel* showing_label(QWidget* widget) {
  for (auto* label : widget->findChildren<QLabel*>()) {
    if (label->text().startsWith(QStringLiteral("Showing "))) return label;
  }
  return nullptr;
}

QListWidget* job_list_with_id(QWidget* widget, const std::string& job_id) {
  const QString id = QString::fromStdString(job_id);
  for (auto* list : widget->findChildren<QListWidget*>()) {
    for (int row = 0; row < list->count(); ++row) {
      QListWidgetItem* item = list->item(row);
      if (item && item->data(Qt::UserRole).toString() == id) return list;
    }
  }
  return nullptr;
}

}  // namespace

int main(int argc, char** argv) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);

  // The strip cannot know why a request failed, so it must not say the server is unreachable.
  rp::dashboard::common::ScreenStatusStrip failed;
  failed.set_error(QStringLiteral("HTTP 500: the handler raised"));
  expect(failed.accessibleDescription().startsWith(QStringLiteral("HTTP 500: the handler raised")),
         "error strip shows the caller's message");
  expect(!failed.accessibleDescription().contains(QStringLiteral("is unreachable")),
         "an HTTP 500 is not reported as an unreachable server");
  expect(failed.accessibleDescription().contains(QStringLiteral("just art-serve")),
         "error strip still says how to start the server");

  auto screen = create_jobs_screen();
  expect(screen != nullptr && screen->descriptor().id == "jobs", "JobQueueScreen registered");

  auto* widget = dynamic_cast<JobQueueWidget*>(screen->widget());
  expect(widget != nullptr, "JobQueueWidget cast");
  widget->resize(1024, 680);
  widget->show();
  app.processEvents();

  QFrame* strip = status_strip(widget);
  expect(strip != nullptr, "Job Queue uses ScreenStatusStrip");
  expect(strip->property("statusState").toString() == QLatin1String("empty"),
         "empty queue uses the status strip");
  const QString empty_copy = strip_text(strip);
  expect(empty_copy.contains(QStringLiteral("Queue a job on the left")),
         "empty state says to queue a job");
  expect(empty_copy.contains(QStringLiteral("press F5")),
         "empty state says to press F5");

  const int hint_w = widget->minimumSizeHint().width();
  if (hint_w >= 1100) {
    std::cerr << "FAIL: minimumSizeHint width " << hint_w << " px is not under 1100\n";
    return 1;
  }

  bool found_muted_label = false;
  for (auto* child : widget->findChildren<QWidget*>()) {
    const QString ss = child->styleSheet();
    expect(!ss.contains(QStringLiteral("#8f9bb3"), Qt::CaseInsensitive), "no hardcoded #8f9bb3");
    expect(!ss.contains(QStringLiteral("#9aa7bd"), Qt::CaseInsensitive), "no hardcoded #9aa7bd");
    expect(!ss.contains(QStringLiteral("#7d8aa3"), Qt::CaseInsensitive), "no hardcoded #7d8aa3");
    if (auto* label = qobject_cast<QLabel*>(child); label && label->objectName() == QLatin1String("mutedLabel")) {
      found_muted_label = true;
    }
  }
  expect(found_muted_label, "Job Queue uses theme-aware mutedLabel");

  QLineEdit* search = filter_edit(widget);
  expect(search != nullptr && search->isClearButtonEnabled(),
         "job filter field has its clear button on");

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
  expect(strip->property("statusState").toString() == QLatin1String("hidden"),
         "a loaded job clears the empty state");
  const int populated_w = widget->minimumSizeHint().width();
  if (populated_w >= 1100) {
    std::cerr << "FAIL: populated minimumSizeHint width " << populated_w
              << " px is not under 1100\n";
    return 1;
  }

  QLabel* count = showing_label(widget);
  expect(count != nullptr && count->objectName() == QLatin1String("mutedLabel"),
         "Showing count uses mutedLabel");
  expect(count->text() == QString::fromStdString(format_showing_count(1, 1)),
         "count reads Showing 1 of 1");

  QListWidget* jobs_list = job_list_with_id(widget, j.id);
  expect(jobs_list != nullptr && jobs_list->count() == 1, "job list has the queued job");
  QListWidgetItem* only = jobs_list->item(0);
  expect(only->data(Qt::UserRole).toString().toStdString() == j.id,
         "row stores the job id in UserRole");
  expect(only->text() != only->data(Qt::UserRole).toString(),
         "visible label is not the raw job id");
  expect(only->text().contains(QStringLiteral("smoke.asset")), "visible label shows the asset id");

  JobRecord second;
  second.id = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
  second.workflow = "portrait.v1";
  second.asset_id = "zeta.asset";
  second.status = "kept";
  second.image_sha256 = "0123456789abcdef0123456789abcdef";
  widget->set_jobs({j, second});
  widget->select_job(j.id);
  expect(widget->selected_job_id() == j.id, "selection stays on the first job");
  expect(showing_label(widget)->text() == QString::fromStdString(format_showing_count(2, 2)),
         "count reads Showing 2 of 2");

  widget->set_filters_and_sort(JobFilter::All, QString(), QStringLiteral("title_asc"));
  jobs_list = job_list_with_id(widget, j.id);
  expect(jobs_list != nullptr, "list still carries the selected job id after sort");
  bool saw_zeta_role = false;
  for (int row = 0; row < jobs_list->count(); ++row) {
    QListWidgetItem* item = jobs_list->item(row);
    if (item->text().contains(QStringLiteral("zeta.asset"))) {
      expect(item->data(Qt::UserRole).toString().toStdString() == second.id,
             "sorted label keeps the job id in UserRole");
      saw_zeta_role = true;
    }
  }
  expect(saw_zeta_role, "title sort still shows zeta.asset");

  search->setText(QStringLiteral("zeta"));
  app.processEvents();
  expect(widget->selected_job_id() == j.id, "filtering does not drop the selected job id");
  expect(showing_label(widget)->text() == QString::fromStdString(format_showing_count(1, 2)),
         "count reads Showing 1 of 2");
  expect(jobs_list->count() == 1, "filter leaves one visible job");
  expect(jobs_list->item(0)->data(Qt::UserRole).toString().toStdString() == second.id,
         "filtered row stores the visible job id");
  expect(!jobs_list->item(0)->text().contains(QString::fromStdString(second.id)),
         "filtered label does not replace the id with the full id string");

  search->setText(QStringLiteral("no-such-job"));
  app.processEvents();
  expect(widget->selected_job_id() == j.id, "a miss still keeps the selected job id");
  expect(strip->property("statusState").toString() == QLatin1String("empty"),
         "a filter miss uses the empty status strip");
  expect(strip_text(strip).contains(QStringLiteral("Clear the filter")),
         "filter miss says to clear the filter");

  search->clear();
  app.processEvents();
  expect(widget->selected_job_id() == j.id, "clearing the filter keeps the selected job id");
  expect(strip->property("statusState").toString() == QLatin1String("hidden"),
         "clearing the filter hides the empty state");
  expect(jobs_list->count() == 2, "clearing the filter restores both jobs");

  widget->select_job(j.id);
  jobs_list->setFocus();
  app.processEvents();
  const std::string before_outside = widget->selected_job_id();
  QKeyEvent outside_j(QEvent::KeyPress, Qt::Key_J, Qt::NoModifier);
  QApplication::sendEvent(widget, &outside_j);
  expect(widget->selected_job_id() == before_outside, "j outside the list does not move selection");

  QTest::keyClick(jobs_list, Qt::Key_J);
  expect(widget->selected_job_id() == second.id, "j moves the selection down");
  QTest::keyClick(jobs_list, Qt::Key_K);
  expect(widget->selected_job_id() == j.id, "k moves the selection up");
  QTest::keyClick(jobs_list, Qt::Key_Down);
  expect(widget->selected_job_id() == second.id, "Down moves the selection down");
  QTest::keyClick(jobs_list, Qt::Key_Up);
  expect(widget->selected_job_id() == j.id, "Up moves the selection up");

  bool saw_reload_cmd = false;
  for (const auto& cmd : screen->commands()) {
    if (cmd.id == "jobs.reload" && cmd.shortcut == "F5") saw_reload_cmd = true;
  }
  expect(saw_reload_cmd, "palette command jobs.reload is F5");

  rp::dashboard::ApiClient closed_port(rp::dashboard::ApiTarget{
      rp::dashboard::validate_control_url("http://127.0.0.1:1").url, {}});
  widget->set_api_client(&closed_port);
  bool saw_error = false;
  QObject::connect(widget, &JobQueueWidget::error_occurred, &app, [&](const QString&) {
    saw_error = true;
  });
  jobs_list->setFocus();
  QTest::keyClick(jobs_list, Qt::Key_F5);
  for (int i = 0; i < 50 && !saw_error; ++i) {
    QCoreApplication::processEvents(QEventLoop::AllEvents, 50);
    QTest::qWait(20);
  }
  if (!saw_error) {
    std::cerr << "FAIL: F5 did not reload; statusState="
              << strip->property("statusState").toString().toStdString() << "\n";
    return 1;
  }
  expect(strip->property("statusState").toString() == QLatin1String("error"),
         "a failed reload uses the error status strip");
  const QString error_copy = strip_text(strip);
  expect(error_copy.contains(QStringLiteral("just art-serve")),
         "error state says to start the control server");

  if (const char* port_env = std::getenv("RP_JOBS_LIVE_PORT"); port_env && *port_env) {
    rp::dashboard::ApiClient live(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url(std::string("http://127.0.0.1:") + port_env).url, {}});
    widget->set_api_client(&live);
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
