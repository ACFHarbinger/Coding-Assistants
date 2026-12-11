// Offscreen smoke test for the ca-overview screen, against a scripted CaTransport: the
// three tabs fill from the routes, failures show in place, and no request goes out
// without an API client.

#include <QApplication>
#include <QHeaderView>
#include <QScrollBar>

#include <iostream>
#include <string>

#include "screens/ca_overview/ca_overview_screen.hpp"
#include "screens/ca_overview/ca_test_support.hpp"
#include "support/isolated_settings.hpp"

namespace {

int g_failures = 0;

void check(bool cond, const std::string& msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    ++g_failures;
  }
}

const char* kAgents = R"([
  {"id":"claude","display_name":"Claude","team_member":true,"oversight_role":"lead","effective_oversight_role":"lead"},
  {"id":"grok","display_name":"Grok","team_member":false,"oversight_role":null,"effective_oversight_role":null},
  {"id":"human","display_name":"Human","team_member":false}])";
const char* kMetrics = R"([{"agent_id":"claude","lines_written":15,"tokens_used":1050,"tokens_cached":200,
  "provider_calls":2,"output_chars":5100,"updated_at":"2026-12-11T10:00:00Z"}])";
const char* kTasks = R"([
  {"id":"t-2","title":"Review the plan","status":"failed","created_at":"a","updated_at":"2026-12-11T10:05:00Z","steps":[{},{}],"step_index":1},
  {"id":"t-1","title":"Draft the plan","status":"completed","created_at":"a","updated_at":"2026-12-11T09:00:00Z","steps":[{}],"step_index":0}])";
const char* kTimeline = R"({"task":{"id":"t-2","title":"Review the plan"},"status":"failed","duration_seconds":125,
  "failure_reason":"Task terminated in failed status","involved_agents":["claude","gemini"],"is_paused":false,
  "events":[{"id":"e1","event_type":"task_created","actor":"claude","target":null,"summary":"Task created",
             "detail":"ws","status":"completed","step_index":0,"timestamp":"t1","task_id":"t-2","metadata":{}},
            {"id":"e2","event_type":"wake","actor":"hub","target":"gemini","summary":"Wake requested",
             "detail":"Reason: x","status":"paused","step_index":null,"timestamp":"t2","task_id":"t-2","metadata":{}}]})";
const char* kActivity = R"([{"id":"t-2","kind":"task","title":"Review the plan","status":"failed","workspace_path":"/w",
  "started_at":"a","updated_at":"b","agents":["claude","gemini"],"message_count":3,"capture_count":0,
  "files":[{"path":"/w/a.rs","operation":"write","observed_at":"c","content_hash":null,"status":"approved"}],
  "commands":[{"cmdline":["cargo","test"],"raw":"cargo test","exe":"cargo","observed_at":"d","attribution":"claude","source":"audit"}]}])";

}  // namespace

int main(int argc, char* argv[]) {
  rp::dashboard::test::IsolatedSettings isolated_settings;
  QApplication app(argc, argv);
  using namespace rp::dashboard::ca_overview_ops;
  using rp::dashboard::ca_overview_ops::test::FakeTransport;

  // Without an API client nothing is sent and the failure is shown.
  {
    CaOverviewScreen screen(nullptr);
    check(screen.descriptor().id == "ca-overview" && screen.descriptor().group == "Agents",
          "ca-overview sits in the Agents group");
    screen.attach(rp::dashboard::ScreenContext{});
    screen.on_activated({"ca-overview", {}});
    app.processEvents();
    check(screen.overview_widget()->error_label()->text().contains("no API client"),
          "no API client: the error says so");
  }

  FakeTransport fake;
  fake.reply("GET", "/ca/agents", 200, kAgents);
  fake.reply("GET", "/ca/metrics", 200, kMetrics);
  fake.reply("GET", "/ca/tasks", 200, kTasks);
  fake.reply("GET", "/ca/messages/counts", 200, R"({"tasks":3,"wakes":2,"goals":2})");
  fake.reply("GET", "/ca/wakes", 200, R"([{"id":"w1"},{"id":"w2"}])");
  fake.reply("GET", "/ca/activity/timeline", 200, kTimeline);
  fake.reply("GET", "/ca/activity", 200, kActivity);

  CaOverviewScreen screen(nullptr, &fake);
  CaOverviewWidget* w = screen.overview_widget();
  w->set_clock([] { return int64_t{1765450800}; });
  w->resize(1200, 800);
  w->show();
  fake.deferred = true;  // the batch applies only when the last of the five replies lands
  screen.on_activated({"ca-overview", {}});
  check(fake.count("GET", "/ca/") == 5, "activation sends the five overview GETs");
  check(fake.count("GET", "/ca/wakes?pending_only=true") == 1, "pending wakes are asked for");
  check(w->kpi_values()[0]->text() == "-", "nothing shown before the replies");
  fake.flush();
  fake.deferred = false;
  app.processEvents();

  check(w->error_label()->isHidden(), "no error after a good refresh");
  check(w->kpi_values()[0]->text() == "2" && w->kpi_values()[2]->text() == "1,050", "KPI cards filled");
  check(w->collaboration_table()->horizontalHeaderItem(0)->text() == "Item" &&
            w->collaboration_table()->horizontalHeaderItem(1)->text() == "Count",
        "collaboration headers: the label column, then the count");
  check(w->collaboration_table()->rowCount() == 5, "five collaboration counts");
  check(w->collaboration_table()->item(4, 1)->text() == "2", "pending wakes count");
  check(w->collaboration_table()->verticalScrollBar()->maximum() == 0,
        "every collaboration count shows without scrolling");
  // With taller rows (a theme's padding) the table still grows to fit them.
  w->collaboration_table()->verticalHeader()->setDefaultSectionSize(44);
  w->collaboration_table()->setRowCount(0);
  w->refresh_overview();
  app.processEvents();
  check(w->collaboration_table()->rowCount() == 5 && w->collaboration_table()->verticalScrollBar()->maximum() == 0,
        "taller collaboration rows still show without scrolling");
  check(w->recent_tasks_table()->rowCount() == 2 && w->recent_tasks_table()->item(0, 2)->text() == "Review the plan",
        "recent tasks listed newest first");
  check(w->roster_table()->rowCount() == 2, "roster without human");
  check(w->roster_table()->item(0, 3)->text() == "Team" && w->roster_table()->item(1, 4)->text() == "-",
        "team flag and missing metrics");
  check(w->timeline_task_box()->count() == 2, "the timeline task picker lists the tasks");
  check(w->activity_agent_box()->count() == 4, "the activity agent filter lists every agent plus All");

  // Timeline: double-clicking a recent task opens it.
  emit w->recent_tasks_table()->cellDoubleClicked(0, 2);
  app.processEvents();
  check(w->tabs()->currentIndex() == 1, "double-click opens the timeline tab");
  check(fake.last("GET", "/ca/activity/timeline")->path == "/ca/activity/timeline?task_id=t-2",
        "timeline asked for the clicked task");
  check(w->timeline_table()->rowCount() == 2, "two timeline events");
  check(w->timeline_header()->text().contains("2m 05s") && w->timeline_header()->text().contains("failed"),
        "timeline header: duration and status");
  check(w->timeline_detail()->toPlainText() == "ws", "the first event's detail is shown");
  w->show_timeline("t-2");  // a reload: row 0 is already current, so no currentCellChanged
  app.processEvents();
  check(w->timeline_detail()->toPlainText() == "ws", "a reload still shows the first event's detail");
  check(w->timeline_table()->item(1, 2)->text().isEmpty(), "a null step stays blank");

  // Activity: the tab loads on first show with the filters.
  w->select_tab("activity");
  app.processEvents();
  check(fake.count("GET", "/ca/activity?") == 1, "activity loads when its tab first opens");
  check(w->activity_tree()->topLevelItemCount() == 1 && w->activity_tree()->topLevelItem(0)->childCount() == 2,
        "one item with a file and a command");
  check(w->activity_note()->text().contains("1 items"), "activity summary line");
  {
    QHeaderView* header = w->activity_tree()->header();
    int others = 0;
    for (int col = 1; col < header->count(); ++col) others += header->sectionSize(col);
    check(header->sectionResizeMode(0) == QHeaderView::Stretch && !header->stretchLastSection() &&
              header->sectionSize(0) + others >= w->activity_tree()->viewport()->width() - 2 &&
              header->sectionSize(0) > header->sectionSize(header->count() - 1),
          "the title column (file paths) takes the spare width, not the last column");
  }
  w->activity_range_box()->setCurrentIndex(1);  // last hour
  emit w->activity_range_box()->activated(1);
  app.processEvents();
  check(fake.last("GET", "/ca/activity?")->path.find("since=2025-12-11T10%3A00%3A00.000Z") != std::string::npos,
        "the range filter sends since");

  // Failures are shown in place.
  fake.reply("GET", "/ca/activity", 500, R"({"error": "database is locked"})");
  w->refresh_activity();
  app.processEvents();
  check(w->activity_note()->text().contains("HTTP 500: database is locked"), "activity failure shown");
  fake.reply("GET", "/ca/activity/timeline", 404, R"({"error": "not found: task not found: t-9"})");
  w->show_timeline("t-9");
  app.processEvents();
  // A missing task on a route that exists: the server's text, not "not available yet".
  check(w->timeline_header()->text().contains("HTTP 404: not found: task not found: t-9") &&
            !w->timeline_header()->text().contains("not available"),
        "timeline missing-task failure shows the server text: " + w->timeline_header()->text().toStdString());
  fake.reply("GET", "/ca/activity/timeline", 404, R"({"error": "not found"})");
  w->show_timeline("t-9");
  app.processEvents();
  check(w->timeline_header()->text().contains("not available from control yet"),
        "an unknown timeline route says not available yet");
  fake.unreachable("GET", "/ca/tasks");
  w->refresh_overview();
  app.processEvents();
  check(!w->error_label()->isHidden() && w->error_label()->text().contains("not reachable"),
        "an unreachable route shows in the error line");

  // A deep link opens the timeline of a task.
  fake.reply("GET", "/ca/activity/timeline", 200, kTimeline);
  screen.on_activated({"ca-overview", {{"task_id", "t-2"}}});
  app.processEvents();
  check(w->tabs()->currentIndex() == 1 && w->timeline_table()->rowCount() == 2, "task_id deep link");

  const auto cmds = screen.commands();
  check(cmds.size() == 3 && cmds[0].id == "ca-overview.refresh", "palette commands");

  if (g_failures == 0) {
    std::cout << "ca_overview_gui_smoke_test: all tests passed\n";
    return 0;
  }
  std::cerr << "ca_overview_gui_smoke_test: " << g_failures << " failure(s)\n";
  return 1;
}
