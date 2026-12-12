// Offscreen smoke test for the ca-tasks screen: layout and introspection with no client,
// then the real request path against a canned CA control on 127.0.0.1 port 0 (list,
// timeline, refused actions whose server message must show, advance and retry that
// succeed, and a filter change made while the list GET is still out).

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

// A pending task (advance starts it) and the replies of the two actions.
const char* kWithPending = R"([
 {"id":"t-new","title":"Fresh plan","workspace_path":null,"status":"pending","step_index":0,
  "steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":0}],
  "created_at":"2030-01-02T08:00:00Z","updated_at":"2030-01-02T08:00:00Z","last_message_id":null,
  "attempts":{},"open_agents":[],"pending_agents":[],"max_parallel":1,"require_human_approval":false}
])";
const char* kAdvanced = R"({"id":"t-new","title":"Fresh plan","workspace_path":null,"status":"running",
  "step_index":0,"steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":0}],
  "created_at":"2030-01-02T08:00:00Z","updated_at":"2030-01-02T08:01:00Z","last_message_id":null,
  "attempts":{"0":1},"open_agents":[],"pending_agents":[],"max_parallel":1,
  "require_human_approval":false})";
const char* kRetried = R"({"id":"t-new","title":"Fresh plan","workspace_path":null,"status":"running",
  "step_index":0,"steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":0}],
  "created_at":"2030-01-02T08:00:00Z","updated_at":"2030-01-02T08:02:00Z","last_message_id":null,
  "attempts":{"0":2},"open_agents":[],"pending_agents":[],"max_parallel":1,
  "require_human_approval":false})";
// The list after a retry past max_retries: the store marked the task failed while refusing.
const char* kFailedOnly = R"([
 {"id":"t-new","title":"Fresh plan","workspace_path":null,"status":"failed","step_index":0,
  "steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":0}],
  "created_at":"2030-01-02T08:00:00Z","updated_at":"2030-01-02T08:03:00Z","last_message_id":null,
  "attempts":{"0":2},"open_agents":[],"pending_agents":[],"max_parallel":1,"require_human_approval":false}
])";
const char* kRunningOnly = R"([
 {"id":"t-new","title":"Fresh plan","workspace_path":null,"status":"running","step_index":0,
  "steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":0}],
  "created_at":"2030-01-02T08:00:00Z","updated_at":"2030-01-02T08:01:00Z","last_message_id":null,
  "attempts":{"0":1},"open_agents":[],"pending_agents":[],"max_parallel":1,"require_human_approval":false}
])";

// GET /ca/tasks/{id} for a task the running filter hides.
const char* kDoneTask = R"({"id":"t-done","title":"Finished plan","workspace_path":"/w","status":"done",
  "step_index":1,"steps":[{"agent":"claude","instruction":"Plan","parallel_group":null,"max_retries":1}],
  "created_at":"2030-01-01T08:00:00Z","updated_at":"2030-01-01T08:30:00Z","last_message_id":null,
  "attempts":{},"open_agents":[],"pending_agents":[],"max_parallel":4,"require_human_approval":true})";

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

  // --- Advance and retry that succeed -------------------------------------------------
  fake.reply("GET /ca/tasks", 200, kWithPending);
  fake.reply("POST /ca/tasks/advance", 200, kAdvanced);
  fake.reply("POST /ca/tasks/retry", 200, kRetried);
  w->status_filter()->setCurrentIndex(0);  // all
  check(wait_for([&] { return w->task_table()->rowCount() == 1; }), "pending task listed");
  check(w->selected() && w->selected()->id == "t-new", "pending task selected");
  // No timeline is canned for t-new: its 404 must land in the timeline header, never in the
  // main banner (that race made "no banner after a success" below flaky under load).
  check(wait_for([&] { return w->timeline_text().contains("not found"); }),
        "a timeline 404 shows in the timeline header");
  check(w->problem_text().isEmpty(), "a timeline 404 does not fill the main banner");
  check(w->advance_button()->isEnabled() && !w->retry_button()->isEnabled(),
        "pending: advance, no retry");
  w->from_edit()->setText(QStringLiteral(" human "));
  w->note_edit()->setText(QStringLiteral("go"));
  w->advance_button()->click();
  check(wait_for([&] { return fake.count("POST", "/ca/tasks/advance") == 1; }), "advance sent");
  bool advance_ok = false;
  for (const auto& s : fake.seen()) {
    if (s.target == "/ca/tasks/advance") advance_ok = s.body == R"({"from":"human","id":"t-new","note":"go"})";
  }
  check(advance_ok, "advance body (from trimmed)");
  check(wait_for([&] { return w->result_text() == "Advanced: now Running, Stage 1 of 1"; }),
        "advance result names the new status");
  check(w->note_edit()->text().isEmpty(), "note cleared after the action");
  check(wait_for([&] {
          return fake.count("GET", "/ca/activity/timeline?task_id=t-new") >= 2 &&
                 w->timeline_text().contains("not found");
        }),
        "the refresh after advance reloads the timeline");
  check(w->problem_text().isEmpty(), "no banner after a success");

  fake.reply("GET /ca/tasks", 200, kRunningOnly);
  w->refresh();
  check(wait_for([&] { return w->retry_button()->isEnabled(); }), "running: retry offered");
  check(w->selected() && w->selected()->id == "t-new", "selection kept across the refresh");
  w->from_edit()->clear();
  w->retry_button()->click();
  check(wait_for([&] { return w->result_text() == "Retried: now Running, Stage 1 of 1"; }),
        "retry result");
  bool retry_ok = false;
  for (const auto& s : fake.seen()) {
    if (s.target == "/ca/tasks/retry") retry_ok = s.body == R"({"from":null,"id":"t-new","note":null})";
  }
  check(retry_ok, "retry body");

  // --- A filter change while the list GET is out is not dropped -----------------------
  fake.reply("GET /ca/tasks", 200, kTasks);
  fake.reply("GET /ca/tasks?status=running", 200, kRunningOnly);
  const int running_before = fake.count("GET", "/ca/tasks?status=running");
  w->refresh();                            // all: in flight
  w->status_filter()->setCurrentIndex(2);  // running: asked for while the first is out
  check(wait_for([&] {
          return fake.count("GET", "/ca/tasks?status=running") == running_before + 1 &&
                 w->task_table()->rowCount() == 1;
        }),
        "the newer filter's rows win");
  QApplication::processEvents(QEventLoop::AllEvents, 100);
  check(w->task_table()->rowCount() == 1 && w->task_table()->item(0, 0)->text() == "Fresh plan",
        "the stale all-tasks reply is not shown");

  // --- Retry refused by the store: the server's text shows ---------------------------
  fake.reply("POST /ca/tasks/retry", 400,
             R"({"error":"invalid argument: parallel window is full; complete an open member to wake queued agents"})");
  w->retry_button()->click();
  check(wait_for([&] { return w->problem_text().contains("parallel window is full"); }),
        "the parallel-window refusal is shown");

  // --- A refusal that changed the task: the task is read again ------------------------
  // tasks.py retry_task: past max_retries the store marks the task failed, then refuses.
  // (Wait out the refresh the refusal above started, then the all-filter list.)
  QApplication::processEvents(QEventLoop::AllEvents, 200);
  fake.reply("GET /ca/tasks", 200, kRunningOnly);
  const int all_lists = fake.count("GET", "/ca/tasks");
  w->status_filter()->setCurrentIndex(0);  // all
  check(wait_for([&] { return fake.count("GET", "/ca/tasks") == all_lists + 1; }), "the all-filter list is read");
  QApplication::processEvents(QEventLoop::AllEvents, 200);
  check(w->selected() && w->selected()->id == "t-new" && w->retry_button()->isEnabled(),
        "running task selected under the all filter");
  fake.reply("GET /ca/tasks", 200, kFailedOnly);
  fake.reply("POST /ca/tasks/retry", 400,
             R"({"error":"invalid argument: max_retries (0) exhausted for stage 0 (attempts=2); task marked failed"})");
  const int lists_before_refusal = fake.count("GET", "/ca/tasks");
  w->retry_button()->click();
  check(wait_for([&] { return w->problem_text().contains("task marked failed"); }), "the refusal is shown");
  check(wait_for([&] { return fake.count("GET", "/ca/tasks") > lists_before_refusal; }),
        "a refused action reads the task again");
  check(wait_for([&] { return w->selected() && w->selected()->status == "failed"; }),
        "the task the server marked failed shows as failed");
  QApplication::processEvents(QEventLoop::AllEvents, 100);
  check(w->problem_text().contains("task marked failed"), "the reload keeps the refusal on screen");
  check(!w->retry_button()->isEnabled() && !w->cancel_button()->isEnabled(), "failed: no retry or cancel");
  w->status_filter()->setCurrentIndex(2);  // back to running for the next part
  check(wait_for([&] { return w->task_table()->rowCount() == 1 && w->selected() && w->selected()->id == "t-new"; }),
        "running filter again");

  // --- Navigating to a task the filter hides: GET /ca/tasks/{id} ---------------------
  fake.reply("GET /ca/tasks/t-done", 200, kDoneTask);
  fake.reply("GET /ca/activity/timeline?task_id=t-done", 200, kTimeline);
  screen.on_activated({"ca-tasks", {{"task", "t-done"}}});  // filter is still Running
  check(wait_for([&] { return w->selected() && w->selected()->id == "t-done"; }),
        "the hidden task is read on its own and selected");
  check(fake.count("GET", "/ca/tasks/t-done") == 1, "GET /ca/tasks/{id} sent once");
  check(w->title_label()->text() == "Finished plan", "its detail is shown");
  check(w->task_table()->rowCount() == 1 && w->task_table()->selectionModel()->selectedRows().isEmpty(),
        "the list keeps its filter and selects no row");
  check(wait_for([&] { return w->timeline_tree()->topLevelItemCount() == 1; }),
        "the hidden task's timeline loads");
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/tasks/t-done") == 2; }),
        "a refresh reads the hidden task again");
  QApplication::processEvents(QEventLoop::AllEvents, 100);
  check(w->selected() && w->selected()->id == "t-done", "the hidden task stays selected");

  w->task_table()->selectRow(0);  // picking a listed row drops the pin
  check(w->selected() && w->selected()->id == "t-new", "a listed row can be picked again");
  const int lists_before = fake.count("GET", "/ca/tasks?status=running");
  w->refresh();
  check(wait_for([&] { return fake.count("GET", "/ca/tasks?status=running") >= lists_before + 1; }),
        "refreshed after the pick");
  QApplication::processEvents(QEventLoop::AllEvents, 100);
  check(fake.count("GET", "/ca/tasks/t-done") == 2 && w->selected()->id == "t-new",
        "no detail GET once a listed row is picked");

  screen.on_activated({"ca-tasks", {{"task", "t-gone"}}});
  check(wait_for([&] { return w->problem_text().contains("not found"); }),
        "a missing task's 404 is shown");
  check(w->selected() && w->selected()->id == "t-new", "the list's choice comes back after a 404");

  if (g_failures == 0) {
    std::cout << "ca_tasks_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_tasks_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
