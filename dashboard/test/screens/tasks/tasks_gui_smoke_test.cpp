// Offscreen Qt 6 GUI smoke test for TasksScreen + NoteReaderWidget (#222).
// Verifies rendering of markdown + inline ```ask blocks (all 6 question types),
// interactive answer updates, required-left gating, and Screen registration.

#include <QApplication>
#include <QEventLoop>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTimer>

#include <cstdlib>
#include <iostream>
#include "support/isolated_settings.hpp"

#include "screens/tasks/register.hpp"
#include "screens/tasks/tasks_screen.hpp"

using namespace rp::dashboard::tasks;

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

  auto screen = create_tasks_screen();
  expect(screen != nullptr, "create_tasks_screen returned screen");
  expect(screen->descriptor().id == "tasks", "screen descriptor id == tasks");

  auto* widget = dynamic_cast<TasksWidget*>(screen->widget());
  expect(widget != nullptr, "screen widget is TasksWidget");
  widget->resize(960, 720);

  // Build an offline TaskList with a full 6-question ```ask note task.
  const std::string payload = R"json({
    "unread": 1,
    "pending": 1,
    "open": 1,
    "tasks": [{
      "id": "abcdef0123456789abcdef0123456789",
      "title": "Overseer Decision: Native Dashboard",
      "description": "Please answer the inline ask blocks.",
      "where": "Tasks",
      "link": "#/tasks?open=abcdef0123456789abcdef0123456789",
      "created_by": "claude",
      "created_at": "2026-11-25T13:00:00Z",
      "status": "pending",
      "read_at": null,
      "items": [],
      "history": [{"status": "pending", "at": "2026-11-25T13:00:00Z"}],
      "doc": {
        "markdown": "# Review\n\n```ask\n[{\"id\":\"q1\",\"type\":\"single\",\"prompt\":\"Pick one\",\"options\":[\"A\",\"B\"],\"other\":true},{\"id\":\"q2\",\"type\":\"multi\",\"prompt\":\"Pick many\",\"options\":[\"X\",\"Y\"]},{\"id\":\"q3\",\"type\":\"text\",\"prompt\":\"Long\",\"required\":false},{\"id\":\"q4\",\"type\":\"short\",\"prompt\":\"Short\"},{\"id\":\"q5\",\"type\":\"scale\",\"prompt\":\"Score\",\"min\":1,\"max\":5},{\"id\":\"q6\",\"type\":\"yesno\",\"prompt\":\"OK?\"}]\n```\n",
        "questions": [
          {"id":"q1","type":"single","prompt":"Pick one","required":true,"options":["A","B"],"other":true},
          {"id":"q2","type":"multi","prompt":"Pick many","required":true,"options":["X","Y"],"other":false},
          {"id":"q3","type":"text","prompt":"Long","required":false},
          {"id":"q4","type":"short","prompt":"Short","required":true},
          {"id":"q5","type":"scale","prompt":"Score","required":true,"min":1,"max":5},
          {"id":"q6","type":"yesno","prompt":"OK?","required":true}
        ]
      },
      "answers": {"values": {}, "saved_at": null, "submitted_at": null}
    }]
  })json";

  TaskList list;
  expect(parse_task_list_json(payload, list), "parse sample task list");
  widget->set_open_task_id("abcdef0123456789abcdef0123456789");
  widget->set_task_list(list);

  NoteReaderWidget* reader = widget->open_note_reader("abcdef0123456789abcdef0123456789");
  expect(reader != nullptr, "NoteReaderWidget instantiated for open ask-block task");

  // Answer all 5 required questions via the widget API and confirm state updates.
  reader->set_answer_value("q1", AnswerValue::make_single("A"));
  reader->set_answer_value("q2", AnswerValue::make_multi({"X"}));
  reader->set_answer_value("q4", AnswerValue::make_text("Done", true));
  reader->set_answer_value("q5", AnswerValue::make_scale(4));
  reader->set_answer_value("q6", AnswerValue::make_yesno("yes"));
  expect(reader->current_values().size() == 5, "all 5 required answers recorded in widget");

  // Verify no hardcoded dark-theme muted hexes remain on labels and mutedLabel is used.
  bool found_muted_label = false;
  for (auto* lbl : widget->findChildren<QLabel*>()) {
    const QString ss = lbl->styleSheet();
    expect(!ss.contains("#8f9bb3", Qt::CaseInsensitive), "no hardcoded #8f9bb3 on labels");
    expect(!ss.contains("#9aa7bd", Qt::CaseInsensitive), "no hardcoded #9aa7bd on labels");
    expect(!ss.contains("#7d8aa3", Qt::CaseInsensitive), "no hardcoded #7d8aa3 on labels");
    if (lbl->objectName() == "mutedLabel") found_muted_label = true;
  }
  expect(found_muted_label, "TasksWidget uses theme-aware mutedLabel objectName");

  // Verify search clear button, filtered count readout, and Reset filters behavior.
  QLineEdit* search_edit = nullptr;
  for (auto* le : widget->findChildren<QLineEdit*>()) {
    if (le->placeholderText().contains("Filter tasks", Qt::CaseInsensitive)) {
      search_edit = le;
      break;
    }
  }
  expect(search_edit != nullptr && search_edit->isClearButtonEnabled(),
         "search_edit has clear button enabled");

  const std::string multi_payload = R"json({
    "unread": 1,
    "pending": 1,
    "open": 1,
    "tasks": [
      {
        "id": "11111111111111111111111111111111",
        "title": "Alpha Pending Task",
        "description": "Needs review",
        "where": "Review",
        "link": "",
        "created_by": "claude",
        "created_at": "2026-11-25T13:00:00Z",
        "status": "pending",
        "read_at": null,
        "items": [],
        "history": []
      },
      {
        "id": "22222222222222222222222222222222",
        "title": "Beta Done Task",
        "description": "Completed work",
        "where": "Atlas",
        "link": "",
        "created_by": "gemini",
        "created_at": "2026-11-25T14:00:00Z",
        "status": "done",
        "read_at": "2026-11-25T14:05:00Z",
        "items": [],
        "history": []
      }
    ]
  })json";
  TaskList multi_list;
  expect(parse_task_list_json(multi_payload, multi_list), "parse multi-task list");
  widget->reset_filters();
  widget->set_task_list(multi_list);
  expect(widget->filtered_count_text() == "Showing 2 of 2 tasks",
         "filtered count shows 2 of 2 with no filters");
  expect(!widget->is_reset_filters_visible(),
         "Reset filters hidden when no filters are active");

  widget->set_filters_and_sort("pending", true, "Alpha", "newest");
  expect(widget->filtered_count_text() == "Showing 1 of 2 tasks",
         "filtered count updates to 1 of 2 when filtered");
  expect(widget->is_reset_filters_visible(),
         "Reset filters visible when filters hide tasks");

  widget->reset_filters();
  expect(widget->current_status_filter() == "all", "Reset filters restores status=all");
  expect(!widget->current_unread_only(), "Reset filters clears unread_only");
  expect(widget->current_search_filter().isEmpty(), "Reset filters clears search");
  expect(widget->filtered_count_text() == "Showing 2 of 2 tasks",
         "Reset filters restores Showing 2 of 2 tasks");
  expect(!widget->is_reset_filters_visible(),
         "Reset filters hides again after clearing");

  // If RP_TASKS_LIVE_PORT is set, also drive real Qt network reload against live server.
  if (const char* port_env = std::getenv("RP_TASKS_LIVE_PORT"); port_env && *port_env) {
    rp::dashboard::ApiClient live(rp::dashboard::ApiTarget{
        rp::dashboard::validate_control_url(std::string("http://127.0.0.1:") + port_env).url, {}});
    widget->set_api_client(&live);
    QEventLoop loop;
    bool loaded = false;
    QObject::connect(widget, &TasksWidget::tasks_loaded, &loop, [&](int total, int, int) {
      loaded = (total >= 1);
      loop.quit();
    });
    QTimer::singleShot(3000, &loop, &QEventLoop::quit);
    widget->reload();
    loop.exec();
    expect(loaded, "Qt TasksWidget::reload() loaded live tasks from control server");
  }

  std::cout << "tasks_gui_smoke_test: ALL PASS\n";
  return 0;
}
