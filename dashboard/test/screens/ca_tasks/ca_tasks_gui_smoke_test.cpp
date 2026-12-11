// Offscreen smoke test for the ca-tasks screen: layout and introspection with no client,
// then the real request path against a canned CA control on 127.0.0.1 port 0 (list,
// timeline, an action body, and a refused action whose server message must show).

#include <QApplication>
#include <QElapsedTimer>

#include <functional>
#include <iostream>
#include <string>

#include "screens/ca_tasks/ca_tasks_screen.hpp"
#include "screens/ca_tasks/fake_control.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

bool wait_for(const std::function<bool()>& done, int ms = 5000) {
  QElapsedTimer timer;
  timer.start();
  while (!done() && timer.elapsed() < ms) QApplication::processEvents(QEventLoop::AllEvents, 20);
  return done();
}

const char* kTasks = R"([
 {"id":"t-par","title":"Parallel port","workspace_path":null,"status":"running","step_index":0,
  "steps":[{"agent":"claude","instruction":"Part A","parallel_group":"g1","max_retries":0},
           {"agent":"grok","instruction":"Part B","parallel_group":"g1","max_retries":0},
           {"agent":"gemini","instruction":"Merge","parallel_group":null,"max_retries":0}],
  "created_at":"2030-01-01T09:00:00Z","updated_at":"2030-01-01T09:05:00Z","last_message_id":null,
  "attempts":{"0":1},"open_agents":["claude","grok"],"pending_agents":[],"max_parallel":2,
  "require_human_approval":false},
 {"id":"t-done","title":"Finished plan","workspace_path":"/w","status":"done","step_index":1,
  "steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":1}],
  "created_at":"2030-01-01T08:00:00Z","updated_at":"2030-01-01T08:30:00Z","last_message_id":null,
  "attempts":{},"open_agents":[],"pending_agents":[],"max_parallel":4,"require_human_approval":true}
])";

const char* kTimeline = R"({"status":"running","duration_seconds":300,"is_paused":false,
 "failure_reason":null,"involved_agents":["claude","grok"],"task":{},
 "events":[{"id":"e1","timestamp":"2030-01-01T09:00:00Z","event_type":"task_created",
   "actor":"claude","target":null,"summary":"Task created: Parallel port","detail":"",
   "status":"completed","step_index":0,"metadata":{}}]})";

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_tasks;

  // --- No client: layout only -------------------------------------------------------
  {
    CaTasksScreen screen(nullptr);
    check(screen.descriptor().id == "ca-tasks", "screen id");
    check(screen.descriptor().group == "Agents", "Agents group");
    screen.attach(rp::dashboard::ScreenContext{});
    screen.on_activated({"ca-tasks", {}});
    CaTasksWidget* w = screen.tasks_widget();
    w->resize(1100, 720);
    w->show();
    app.processEvents();
    check(w->task_table()->rowCount() == 0, "no request without a client");
    check(w->title_label()->text() == "No workflow tasks yet", "empty detail");
    check(!w->advance_button()->isEnabled(), "no actions without a task");
    check(w->status_filter()->count() == 8, "eight status filters");
    w->show_problem(403, "overseer role required", "");
    check(w->problem_text().contains("overseer role required"), "403 message shown");
    check(w->problem_text().contains("not the overseer"), "403 names the account");
    check(screen.commands().size() == 1, "one palette command");
  }

  // --- Against a canned control -----------------------------------------------------
  rp::dashboard::test::FakeControl fake;
  fake.reply("GET /ca/tasks", 200, kTasks);
  fake.reply("GET /ca/activity/timeline?task_id=t-par", 200, kTimeline);
  fake.reply("POST /ca/tasks/complete-member", 400,
             R"({"error":"invalid argument: agent 'grok' is not in the open parallel set"})");
  fake.reply("POST /ca/tasks/cancel", 403, R"({"error":"overseer role required"})");

  CaTasksScreen screen(nullptr);
  CaTasksWidget* w = screen.tasks_widget();
  w->set_api(fake.make_client(w));
  w->resize(1100, 720);
  w->show();
  screen.on_activated({"ca-tasks", {}});
  check(wait_for([&] { return w->task_table()->rowCount() == 2; }), "two tasks listed");
  check(w->stat_text(0) == "2" && w->stat_text(1) == "1" && w->stat_text(3) == "1", "counts");
  check(w->selected() && w->selected()->id == "t-par", "first task selected");
  check(wait_for([&] { return w->timeline_tree()->topLevelItemCount() == 1; }), "timeline loaded");
  check(w->step_tree()->topLevelItemCount() == 3, "three steps");
  check(w->step_tree()->topLevelItem(0)->text(2) == "Open", "claude open");
  check(w->step_tree()->topLevelItem(2)->text(2) == "Upcoming", "gemini upcoming");
  check(!w->advance_button()->isEnabled(), "advance blocked while members are open");
  check(w->advance_button()->toolTip().contains("claude, grok"), "advance says why");
  check(w->retry_button()->isEnabled() && w->cancel_button()->isEnabled(), "retry and cancel");
  check(w->complete_button()->isEnabled() && w->member_combo()->count() == 2, "members offered");
  check(w->status_pill()->property("pillTone").toString() == "ok", "running pill tone");

  // A refused write shows the server's message.
  w->member_combo()->setCurrentIndex(1);
  w->complete_button()->click();
  check(wait_for([&] { return !w->problem_text().isEmpty(); }), "400 shown");
  check(w->problem_text().contains("not in the open parallel set"), "store message shown");
  bool body_ok = false;
  for (const auto& s : fake.seen()) {
    if (s.target == "/ca/tasks/complete-member") {
      body_ok = s.body == R"({"agent":"grok","id":"t-par","note":null})";
    }
  }
  check(body_ok, "complete-member body");

  w->cancel_button()->click();
  check(wait_for([&] { return w->problem_text().contains("overseer role required"); }),
        "403 from the server shown");

  // Selecting the done task: no actions.
  w->select_task(QStringLiteral("t-done"));
  check(w->title_label()->text() == "Finished plan", "done task selected");
  check(!w->cancel_button()->isEnabled() && !w->retry_button()->isEnabled(), "done: no actions");

  // Status filter goes to the query.
  w->status_filter()->setCurrentIndex(5);  // done
  check(wait_for([&] { return fake.count("GET", "/ca/tasks?status=done") == 1; }),
        "filter in the query");

  if (g_failures == 0) {
    std::cout << "ca_tasks_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_tasks_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
